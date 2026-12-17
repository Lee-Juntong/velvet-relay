"""Reproducible integration check with real model calls and two isolated nodes."""
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile

import board
import node
import worker
from teams import require


def live():
    with tempfile.TemporaryDirectory() as tmp:
        local, remote = Path(tmp)/"local", Path(tmp)/"remote"
        local.mkdir()
        remote.mkdir()
        os.environ.update(VELVET_HOME=str(local), VELVET_PEER=secrets.token_urlsafe(32))
        patch = json.loads(Path("examples/conditional.json").read_text())
        board.decide(board.propose(patch, "live check"), "approve")
        key, = board.plan([dict(team="greetings", goal="Say Welcome to Velvet Relay.")])
        board.decide(key, "approve")
        require(worker.work(key, 2) == "done", "Conditional team failed")
        result = board.inspect_task(key)
        require(result["steps"] == ["author", "proofreader"] and "Welcome" in result["history"][-1]["text"],
                "Missing required handoff or evidence")
        print("OpenCode conditional handoff passed", flush=True)
        code = """import node
with node.server("127.0.0.1", 0) as server:
    print(server.server_port,flush=True)
    server.serve_forever()"""
        env = dict(os.environ, VELVET_HOME=str(remote))
        with subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, env=env, text=True) as server:
            try:
                port = int(server.stdout.readline())
                config = {"peers":{"lab":{"url":f"http://127.0.0.1:{port}", "key_env":"VELVET_PEER"}}}
                (local/"config.json").write_text(json.dumps(config))
                sent = node.send("lab", "writer", "Write a four-word welcome mentioning Velvet. No tools.")
                require(node.sync(sent)["status"] == "pending", "Peer bypassed approval")
                code = """import board,worker
task, = board.inspect_task()["tasks"]
board.decide(task["id"], "approve")
print(worker.work(task["id"]))"""
                state = subprocess.check_output([sys.executable, "-c", code], env=env, text=True)
                require(state.strip() == "done", "Remote step did not complete")
                receipt = node.sync(sent)
                require(receipt["status"] == "done" and "Velvet" in receipt["history"][-1]["text"], "Bad receipt")
                print("OpenCode peer approval and receipt passed")
            finally:
                server.terminate()


if __name__ == "__main__":
    live()
