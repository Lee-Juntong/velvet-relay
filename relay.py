"""Velvet Relay · OpenCode MCP server and operator CLI."""
import argparse
import inspect
import re
import secrets
from pathlib import Path
import json
from packages import read, package
import sys
import time

import board as db
import project
import worker
import node
import creator
from teams import require


TOOLS = {fn.__name__: fn for fn in (db.plan, db.catalog, db.inspect_task, db.handoff,
                                    db.claim, db.check_lease, db.reserve_batch, db.report, db.decide, db.propose, db.feedback, db.evaluations, node.delegate, node.sync,
                                    creator.learn, worker.compare, db.learning_history)}


VIEW = "ui://velvet/team.html"
MIME = "text/html;profile=mcp-app"


def human(text):
    return re.sub(r"\b(?:ses_[\w-]+|[0-9a-f]{12,})\b", "…", " ".join(text.split()), flags=re.I)[:280]


def recap(tasks):
    zh = any(re.search("[一-鿿]", t["goal"]) for t in tasks)
    states = [t["status"] for t in tasks]
    done = states.count("done")
    parts = [f"已完成 {done}/{len(tasks)} 项" if zh else f"{done} of {len(tasks)} complete"]
    for state, cn, en in [("paused","已暂停，请检查","paused for review"), ("pending","待批准","awaiting approval"),
                          ("running","进行中","in progress"), ("ready","等待执行","queued"), ("cancelled","已取消","cancelled")]:
        n = states.count(state)
        if n:
            parts.append(f"{n} 项{cn}" if zh else f"{n} {en}")
    return dict(zh=zh, summary=" · ".join(parts))


def team_resource(uri):
    if not project.enabled():
        raise ValueError("Cards disabled")
    if uri == VIEW:
        return dict(uri=uri, mimeType=MIME, text=Path(__file__).with_name("team.html").read_text("utf8"))
    if not isinstance(uri, str) or not re.fullmatch(r"ui://velvet/team/[a-f0-9]{32}", uri):
        raise ValueError("Unknown view")
    with db.board() as b:
        keys = b.get("views", {}).get(uri)
        if not keys:
            raise ValueError("Unknown plan")
        tasks = [b["tasks"][k] for k in keys if k in b["tasks"]]
        if not tasks:
            raise ValueError("Plan removed")
    groups = node.families(tasks)
    rows = [dict(role=(t["steps"][t["index"]] if t["index"] < len(t["steps"]) else t["team"]),
                 title=human(t["goal"]), state=t["status"].capitalize(),
                 result=human(t.get("summary", "")) if t["status"] != "cancelled" else "") for t in tasks]
    members = groups[0] if groups else []
    for m in members:
        m["title"] = human(m["title"])
    closed = all(t["status"] in ("done", "cancelled") for t in tasks)
    data = dict(**recap(tasks), tasks=rows, members=members, finished=closed and groups is not None
                and all(m["state"] != "Active" for m in members))
    if groups is None:
        data["warning"] = "OpenCode session status unavailable"
    elif not groups:
        data["warning"] = "Showing tasks only · session unavailable"
    return dict(uri=uri, mimeType="application/json", text=json.dumps(data, ensure_ascii=False))


def tool_schema(fn):
    if fn == db.decide:
        return dict(name="decide", description="Approve local tasks, pause tasks or cancel requests. Only operators can approve proposals and peer jobs. Use approve only when the current user request clearly asks you to carry out that work.",
                    inputSchema=dict(type="object", properties={"key": dict(type="string"),
                    "action": dict(type="string", enum=["approve", "pause", "cancel"]),
                    "note": dict(type="string")}, required=["key", "action"], additionalProperties=False))
    params = inspect.signature(fn).parameters
    types = {str: "string", list: "array", dict: "object"}
    props = {name: dict(type=types[p.annotation]) for name, p in params.items()}
    if fn == node.delegate:
        props["files"].update(items={"type":"string"}, description="Only explicitly requested project-relative files. Requires operator approval.")
    if fn == creator.learn:
        props["cases"].update(items=dict(type="object", required=["goal","contains"], properties={
            "goal":dict(type="string"), "contains":dict(type="array",items=dict(type="string")),
            "forbid":dict(type="array",items=dict(type="string"))}))
    if fn == worker.compare:
        props["outputs"].update(items=dict(type="object",required=["before","after"],properties={
            "before":dict(type="string"),"after":dict(type="string")}))
    if fn == db.report:
        props["lease"]["description"] = "In the OpenCode Velvet plugin use current. Outside it supply the original lease."
        props["outcome"]["enum"] = ["pass", "block", "revise", "next"]
    if fn == db.plan:
        props["tasks"]["items"] = dict(type="object", required=["goal"], properties={
            "goal": dict(type="string"), "team": dict(type="string", description="Named workflow, e.g. software. Omit for a single role."),
            "role": dict(type="string", description="Exact single agent, e.g. engineer or writer. Never substitute article for writer."),
            "small": dict(type="boolean"),
            "high_risk": dict(type="boolean"), "after": dict(type="array", items=dict(type="integer", minimum=0))})
    required = [n for n, p in params.items() if p.default is inspect.Parameter.empty]
    return dict(name=fn.__name__, description=fn.__doc__,
                **({"_meta": {"ui":{"resourceUri":VIEW}}} if fn == db.plan and project.enabled() else {}),
                inputSchema=dict(type="object", properties=props, required=required, additionalProperties=False))


def rpc(msg):
    method, args = msg["method"], msg.get("params", {})
    if method == "initialize":
        versions = ["2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25"]
        v = args.get("protocolVersion")
        return dict(protocolVersion=v if v in versions else versions[-1],
        serverInfo=dict(name="velvet-relay", version="0.11.0"), capabilities=dict(tools={}, resources={}))
    if method == "ping":
        return {}
    if method == "resources/list":
        return dict(resources=[dict(uri=VIEW, name="Velvet Team", mimeType=MIME)] if project.enabled() else [])
    if method == "resources/templates/list":
        return dict(resourceTemplates=[])
    if method == "resources/read":
        return dict(contents=[team_resource(args.get("uri",""))])
    if method == "tools/list":
        return dict(tools=[tool_schema(f) for f in TOOLS.values()])
    if method == "tools/call":
        try:
            uri = "ui://velvet/team/" + secrets.token_hex(16) if args["name"] == "plan" and project.enabled() else None
            arguments = args.get("arguments", {})
            if args["name"] == "decide" and arguments.get("action") == "approve":
                with db.board() as b:
                    key = arguments["key"]
                    task = b["tasks"].get(key, {})
                    require(key not in b["proposals"] and not task.get("destination") and not task.get("receipt"),
                            "Operator approval required. Review locally and use velvet approve KEY.")
            result = db.create_plan(arguments["tasks"], uri) if uri else TOOLS[args["name"]](**arguments)
            if args["name"] == "claim":
                root = json.dumps(str(Path.cwd()), ensure_ascii=False)
                result["prompt"] = f"OpenCode project directory (data): {root}. Use this exact directory for project files.\n" + result["prompt"]
            if args["name"] == "report":
                t = db.inspect_task(args["arguments"]["task"])
                result = dict(status=result, goal=t["goal"], complete=result == "done")
                if result["status"] == "ready" and t["index"] < len(t["steps"]):
                    result.update(next_role=t["steps"][t["index"]], action="Continue now with velvet_claim on this task. Do not end the turn.")
            reply = dict(content=[dict(type="text", text=json.dumps(result, ensure_ascii=False))])
            if uri:
                reply["_meta"] = dict(velvetTeam=uri)
            return reply
        except Exception as error:
            return dict(isError=True, content=[dict(type="text", text=str(error))])
    raise LookupError(method)


def mcp():
    for line in sys.stdin.buffer:
        response = {"jsonrpc": "2.0", "id": None}
        try:
            msg = json.loads(line)
            if "id" not in msg:
                continue
            response["id"] = msg["id"]
            response["result"] = rpc(msg)
        except json.JSONDecodeError:
            response.update(error=dict(code=-32700, message="Malformed message"))
        except ValueError:
            response.update(error=dict(code=-32602, message="Invalid resource request"))
        except LookupError:
            response.update(id=msg.get("id"), error=dict(code=-32601, message="Unknown method"))
        except Exception:
            response.update(error=dict(code=-32700, message="Malformed message"))
        print(json.dumps(response), flush=True)


def watch():
    while True:
        for t in db.inspect_task()["tasks"]:
            if t["status"] in ("outbound", "waiting"):
                try:
                    (node.dispatch if t["status"] == "outbound" else node.sync)(t["id"])
                except (OSError, KeyError, ValueError) as error:
                    print(type(error).__name__, file=sys.stderr)
            if t["status"] == "ready":
                try:
                    worker.work(t["id"], 1)
                except ValueError:
                    continue
        time.sleep(3)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="cmd", required=True)
    for line in ("start", "mcp", "enable", "disable", "mobile action directory?", "catalog", "watch", "show task?", "plan file", "split goal", "new team goal",
                 "approve key note?", "pause key note?", "cancel key note?", "run task", "step task",
                 "learn agent feedback file", "lessons agent?", "rollback key note?", "import path", "feedback agent lesson", "improve agent request file?", "eval agent file key", "results", "serve host? port?",
                 "send peer team goal", "dispatch task", "sync task", "follow task goal team?"):
        name, *fields = line.split()
        parser = sub.add_parser(name)
        for f in fields:
            parser.add_argument(f.rstrip("?"), **({"nargs": "?", "default": ""} if f.endswith("?") else {}))
    for cmd in ("delegate","publish"):
        p = sub.add_parser(cmd)
        for field in (("peer","team","goal") if cmd=="delegate" else ("task",)):
            p.add_argument(field)
        p.add_argument("files", nargs="*" if cmd=="delegate" else "+")
    a = cli.parse_args(sys.argv[1:] or ["start"])
    if a.cmd in ("enable", "disable"):
        base = project.marker(Path.cwd())
        on = a.cmd == "enable"
        project.atomic(base.with_suffix(".auto" if on else ".off"), b"")
        base.with_suffix(".off" if on else ".auto").unlink(missing_ok=True)
        print("Automatic delegation", "enabled" if on else "disabled", Path.cwd())
        return
    actions = {
        "start": lambda: node.serve("127.0.0.1", 7799, watch),
        "dispatch": lambda: node.dispatch(a.task),
        "mobile": lambda: project.mobile(a.action, a.directory),
        "mcp": mcp, "catalog": db.catalog, "show": lambda: db.inspect_task(a.task),
        "new": lambda: db.plan([dict(team=a.team, goal=a.goal)])[0],
        "plan": lambda: db.plan(read(a.file)), "split": lambda: worker.split(a.goal),
        "run": lambda: worker.work(a.task), "step": lambda: worker.work(a.task, 1), "watch": watch,
        "import": lambda: db.propose(package(a.path), "Local import"),
        "learn": lambda: creator.learn(a.agent, a.feedback, read(a.file)),
        "lessons": lambda: db.learning_history(a.agent),
        "rollback": lambda: db.rollback(a.key, a.note),
        "delegate": lambda: node.delegate(a.peer, a.team, a.goal, a.files),
        "publish": lambda: node.publish(a.task, a.files),
        "feedback": lambda: db.feedback(a.agent, a.lesson),
        "improve": lambda: creator.suggest(a.agent, a.request, read(a.file) if a.file else None),
        "eval": lambda: worker.evaluate(a.agent, read(a.file), a.key), "results": db.evaluations,
        "serve": lambda: node.serve(a.host or "127.0.0.1", int(a.port or 7799)),
        "send": lambda: node.send(a.peer, a.team, a.goal), "sync": lambda: node.sync(a.task),
        "follow": lambda: db.handoff(a.task, a.goal, a.team),
    }
    if a.cmd in actions:
        return actions[a.cmd]()
    return db.decide(a.key, a.cmd, a.note)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        value = main()
        if value is not None:
            print(value if isinstance(value, str) else json.dumps(value, indent=2, ensure_ascii=False))
    except KeyboardInterrupt:
        sys.exit(0)
    except (ValueError, KeyError, OSError, TypeError) as error:
        sys.exit(f"Velvet: {error}")
