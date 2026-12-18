"""Bounded, foreground execution. No automatic permission grants or shell command templates."""
import json
import os
import re
import subprocess
import shutil
import sys
import time
from pathlib import Path
import urllib.request

from board import board, briefing, claim, home, inspect_task, plan, report
from teams import merge, require


def settings():
    path = home() / "config.json"
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}


def run(spec, prompt):
    config = settings()
    runtime = spec.get("runtime", "opencode")
    adapter = config.get("runtimes", {}).get(runtime, {})
    model = spec.get("model", adapter.get("model"))
    timeout = config.get("timeout", 600)
    if "url" in adapter:
        headers = {"Content-Type": "application/json"}
        if "key_env" in adapter:
            headers["Authorization"] = "Bearer " + os.environ[adapter["key_env"]]
        body = dict(model=model, messages=[dict(role="user", content=prompt)], stream=False)
        req = urllib.request.Request(adapter["url"], json.dumps(body).encode(), headers)
        with urllib.request.urlopen(req, timeout=timeout) as response:
            return json.load(response)["choices"][0]["message"]["content"].strip()
    args = adapter.get("command")
    kind = adapter.get("bridge", runtime)
    if kind in ("codex-app", "claude-sdk", "autobyteus", "grok", "acp"):
        args = [sys.executable, str(Path(__file__).with_name("bridges.py"))]
        prompt = json.dumps(dict(kind=kind, adapter=adapter, prompt=prompt, model=model))
    if runtime == "opencode" and not args:
        args = ["opencode", "run"]
        if model:
            args += ["--model", model]
        if spec.get("agent"):
            args += ["--agent", spec["agent"]]
    require(isinstance(args, list) and args, f"Configure runtime {runtime} first")
    command = [s.replace("{model}", model or "") for s in args]
    command[0] = shutil.which(command[0]) or command[0]
    if "{prompt}" in command:
        require(not command[0].lower().endswith((".cmd", ".bat")), "Pass text to Windows batch files via stdin")
        command[command.index("{prompt}")] = prompt
        prompt = ""
    hidden = {peer["key_env"] for peer in config.get("peers", {}).values()}
    env = {k: v for k, v in os.environ.items() if not k.startswith("VELVET_") and k not in hidden}
    p = subprocess.run(command, input=prompt, encoding="utf-8", errors="replace", capture_output=True,
                       timeout=timeout, env=env)
    require(p.returncode == 0 and p.stdout.strip(), f"{runtime} failed ({p.returncode}). Check provider and permissions")
    return re.sub(r"\x1b\[[0-9;]*m", "", p.stdout).strip()


def work(task, limit=12):
    for _ in range(limit):
        job = claim(task)
        try:
            output = run(job["spec"], job["prompt"])
            line = output.splitlines()[-1].strip()
            current = inspect_task(task)
            if line.startswith("NEXT ") and line[5:] in current.get("flow", {}).get(job["role"], {}):
                result, target = "next", line[5:]
            elif "flow" not in current and line.startswith("REVISE ") and line[7:] in current["steps"][:current["index"]]:
                result, target = "revise", line[7:]
            else:
                result, target = ("pass" if line == "PASS" else "block"), ""
        except Exception as error:
            output, result, target = f"Runtime error: {type(error).__name__} {str(error)[:200]}", "block", ""
        try:
            status = report(task, job["lease"], output, result, revise=target, target=target)
        except ValueError:
            if inspect_task(task)["status"] in ("cancelled", "paused"):
                return inspect_task(task)["status"]
            raise
        if status != "ready":
            return status
    return "ready"


def split(goal):
    with board() as b:
        pkg = b["package"]
    manager = pkg["agents"]["manager"]
    raw = run(manager, manager["prompt"] + "\nOnly JSON. Available teams: " + str(list(pkg["teams"])) + "\n" + goal)
    return plan(json.loads(raw.removeprefix("```json").removesuffix("```").strip()))


def validate_cases(cases):
    require(isinstance(cases, list) and 1 <= len(cases) <= 8, "Supply 1–8 evaluation cases")
    for case in cases:
        require(isinstance(case, dict) and set(case) <= {"goal", "contains", "forbid"} and
                isinstance(case.get("goal"), str) and case["goal"].strip() and len(case["goal"]) <= 4096,
                "Expected a short case goal, contains and optional forbid")
        for name in ("contains", "forbid"):
            terms = case.get(name, [])
            require(isinstance(terms, list) and (terms or name == "forbid") and len(terms) <= 16 and
                    all(isinstance(s, str) and s.strip() and len(s) <= 256 for s in terms), "Invalid " + name)


def pending(b, proposal, agent=None, cases=None):
    p = b["proposals"].get(proposal, {})
    require(p.get("status") == "pending" and p["version"] == b["version"], "Expected a current pending proposal")
    if cases is not None:
        require(agent == p.get("agent", agent) and cases == p.get("cases", cases), "Agent and cases are frozen")
    return p


def trials(b, agent, cases, proposal):
    p = pending(b, proposal, agent, cases)
    base = b["package"]
    packages = {"before": base, "after": merge(base, p["patch"])}
    pairs = [{name: "This is the first visit to this role. Evaluate only the requested step. "
                "Later review, revision and delivery checks apply only on a return visit. "
                "The verdict concerns completion of the requested step alone.\n" +
                briefing(pkg, agent, pkg["agents"][agent], case["goal"], "") +
              "\nThis is a self-contained simulation. Treat the supplied fixture as the entire record. Judge only the supplied evidence. Do not assume missing facts, invoke tools or change files."
              for name, pkg in packages.items()} for case in cases]
    return pairs, {name: pkg["agents"][agent] for name, pkg in packages.items()}


def score(b, proposal, agent, cases, outputs, source):
    p = pending(b, proposal, agent, cases)
    require(isinstance(outputs, list) and len(outputs) == len(cases) > 0, "Expected one pair per case")
    result = dict(agent=agent, proposal=proposal, cases=[], before=0, after=0, version=p["version"],
                  source=source, at=int(time.time()))
    for case, pair in zip(cases, outputs):
        require(isinstance(pair, dict) and set(pair) == {"before", "after"}, "Expected before and after")
        row = dict(case=case)
        for name, output in pair.items():
            require(isinstance(output, str) and output.strip() and len(output) <= 16384, "Invalid evaluation output")
            lines = output.strip().splitlines()
            evidence = "\n".join(lines[:-1]) if lines[-1].strip() == "PASS" else output
            verdict = re.match(r"(BLOCK|FAIL|REVISE)\b", lines[-1].strip(), re.I)
            missing = [s for s in case["contains"] if s not in evidence]
            forbidden = [s for s in case.get("forbid", []) if s in evidence]
            passed = not (verdict or missing or forbidden)
            result[name] += int(passed)
            row[name] = dict(text=output, passed=passed, missing=missing, forbidden=forbidden,
                             rejected=verdict[1].upper() if verdict else "")
        result["cases"].append(row)
    result["eligible"] = result["after"] == len(cases)
    if "cases" in p:
        p["eligible"] = result["eligible"]
    b["results"].append(result)
    return result


def compare(proposal: str, outputs: list):
    """Score actual before/after text pairs against the learning proposal's original cases, in order."""
    with board() as b:
        p = pending(b, proposal)
        require("cases" in p, "Expected a learning proposal")
        return score(b, proposal, p["agent"], p["cases"], outputs, "submitted")


def evaluate(agent, cases, proposal):
    validate_cases(cases)
    with board() as b:
        pairs, specs = trials(b, agent, cases, proposal)
    outputs = [{k: run(specs[k], text) for k, text in pair.items()} for pair in pairs]
    with board() as b:
        return score(b, proposal, agent, cases, outputs, "runtime")
