"""Velvet Relay · OpenCode MCP server and operator CLI."""
import argparse
import inspect
import json
from packages import read, package
import sys
import time

import board as db
import worker
import node
import creator
from teams import require


TOOLS = {fn.__name__: fn for fn in (db.plan, db.catalog, db.inspect_task, db.handoff,
                                    db.claim, db.report, db.decide, db.propose, db.feedback, db.evaluations, node.delegate)}


def tool_schema(fn):
    if fn == db.decide:
        return dict(name="decide", description="Approve, pause, cancel, or resolve a pending Velvet task or package proposal. Use approve only when the current user request clearly asks you to carry out that work.",
                    inputSchema=dict(type="object", properties={"key": dict(type="string"),
                    "action": dict(type="string", enum=["approve", "pause", "cancel"]),
                    "note": dict(type="string")}, required=["key", "action"], additionalProperties=False))
    params = inspect.signature(fn).parameters
    types = {str: "string", list: "array", dict: "object"}
    props = {name: dict(type=types[p.annotation]) for name, p in params.items()}
    if fn == db.plan:
        props["tasks"]["items"] = dict(type="object", required=["goal"], properties={
            "goal": dict(type="string"), "team": dict(type="string", description="Named workflow, e.g. software. Omit for a single role."),
            "role": dict(type="string", description="Exact single agent, e.g. engineer or writer. Never substitute article for writer."),
            "small": dict(type="boolean"),
            "high_risk": dict(type="boolean"), "after": dict(type="array", items=dict(type="integer", minimum=0))})
    required = [n for n, p in params.items() if p.default is inspect.Parameter.empty]
    return dict(name=fn.__name__, description=fn.__doc__,
                inputSchema=dict(type="object", properties=props, required=required, additionalProperties=False))


def rpc(msg):
    method, args = msg["method"], msg.get("params", {})
    if method == "initialize":
        versions = ["2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25"]
        v = args.get("protocolVersion")
        return dict(protocolVersion=v if v in versions else versions[-1],
        serverInfo=dict(name="velvet-relay", version="0.6.0"), capabilities=dict(tools={}))
    if method == "ping":
        return {}
    if method == "tools/list":
        return dict(tools=[tool_schema(f) for f in TOOLS.values()])
    if method == "tools/call":
        try:
            result = TOOLS[args["name"]](**args.get("arguments", {}))
            if args["name"] == "report":
                t = db.inspect_task(args["arguments"]["task"])
                result = dict(status=result, goal=t["goal"], complete=result == "done")
                if result["status"] == "ready" and t["index"] < len(t["steps"]):
                    result.update(next_role=t["steps"][t["index"]], action="Continue now with velvet_claim on this task. Do not end the turn.")
            return dict(content=[dict(type="text", text=json.dumps(result, ensure_ascii=False))])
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
            response.update(id=msg["id"], result=rpc(msg))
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
    for line in ("start", "mcp", "catalog", "watch", "show task?", "plan file", "split goal", "new team goal",
                 "approve key note?", "pause key note?", "cancel key note?", "run task", "step task",
                 "import path", "feedback agent lesson", "improve agent request file?", "eval agent file key", "results", "serve host? port?",
                 "send peer team goal", "dispatch task", "sync task", "follow task goal team?"):
        name, *fields = line.split()
        parser = sub.add_parser(name)
        for f in fields:
            parser.add_argument(f.rstrip("?"), **({"nargs": "?", "default": ""} if f.endswith("?") else {}))
    a = cli.parse_args(sys.argv[1:] or ["start"])
    actions = {
        "start": lambda: node.serve("127.0.0.1", 7799, watch),
        "dispatch": lambda: node.dispatch(a.task),
        "mcp": mcp, "catalog": db.catalog, "show": lambda: db.inspect_task(a.task),
        "new": lambda: db.plan([dict(team=a.team, goal=a.goal)])[0],
        "plan": lambda: db.plan(read(a.file)), "split": lambda: worker.split(a.goal),
        "run": lambda: worker.work(a.task), "step": lambda: worker.work(a.task, 1), "watch": watch,
        "import": lambda: db.propose(package(a.path), "Local import"),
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
