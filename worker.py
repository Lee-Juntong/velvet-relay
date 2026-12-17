"""Bounded, foreground execution. No automatic permission grants or shell command templates."""
import json
import os
import re
import subprocess
import shutil
import sys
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


def evaluate(agent, cases, proposal):
    with board() as b:
        base = b["package"]
        p = b["proposals"][proposal]
        require(p["status"] == "pending" and p["version"] == b["version"], "Expected a current pending proposal")
        candidate = merge(base, p["patch"])
    result = dict(agent=agent, proposal=proposal, cases=[], before=0, after=0, version=p["version"])
    require(cases, "Supply at least one evaluation")
    for case in cases:
        required = case["contains"]
        require(isinstance(required, list) and required and all(isinstance(s,str) and s for s in required),
                "Supply nonempty strings in contains")
        row = dict(case=case)
        for name, package in (("before", base), ("after", candidate)):
            spec = package["agents"][agent]
            output = run(spec, briefing(package, agent, spec, case["goal"], ""))
            passed = (all(s in output for s in required) and not any(s in output for s in case.get("forbid", []))
                      and output.splitlines()[-1].strip() not in ("BLOCK", "FAIL"))
            result[name] += int(passed)
            row[name] = dict(text=output, passed=passed)
        result["cases"].append(row)
    with board() as b:
        b["results"].append(result)
    return result
