import concurrent.futures
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
import urllib.error
import urllib.request

import board as db
import node
import relay
import video
import worker


class TestRelay(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        env = patch.dict(os.environ, VELVET_HOME=folder.name, VELVET_PEER="x"*32, VELVET_ADMIN="y"*32)
        env.start()
        self.addCleanup(env.stop)

    def ready(self, team="software"):
        task, = db.plan([dict(goal="build", team=team)])
        db.decide(task, "approve")
        return task

    def test_dependencies_revision_and_recovery(self):
        first, second = db.plan([dict(goal="design"), dict(goal="publish", team="article", after=[0])])
        db.decide(second, "approve")
        for key in [first, second]:
            with self.assertRaises(ValueError):
                db.claim(key)
        db.decide(first, "approve")
        lease = db.claim(first)["lease"]
        db.decide(first, "pause")
        db.decide(first, "approve")
        with self.assertRaises(ValueError):
            db.report(first, lease, "late", "pass")
        with patch.object(worker, "run", side_effect=["draft\nPASS", "risk\nREVISE designer"]):
            self.assertEqual(worker.work(first, 2), "ready")
        self.assertEqual(db.inspect_task(first)["index"], 0)
        with patch.object(worker, "run", return_value="receipt\nPASS") as run:
            self.assertEqual(worker.work(first), "done")
            self.assertEqual(run.call_count, 8)
            self.assertIn("risk", run.call_args_list[0].args[1])
        self.assertIn("receipt", db.claim(second)["prompt"])

    def test_concurrent_claim(self):
        key = self.ready()
        def attempt(_):
            try:
                return db.claim(key)["role"]
            except ValueError:
                return None
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            self.assertEqual(list(pool.map(attempt, range(4))).count("designer"), 1)

    def test_routes(self):
        key, = db.plan([dict(goal="minor", small=True)])
        self.assertEqual(db.inspect_task(key)["steps"], ["designer", "engineer", "validator", "delivery", "designer"])
        with self.assertRaises(ValueError):
            db.handoff(key, "sell", "networking")
        child = db.handoff(key, "demo", "video")
        self.assertEqual(db.inspect_task(child)["needs"], [key])
        with self.assertRaises(ValueError):
            db.plan([dict(goal="okay"), dict(goal="cycle", after=[1])])
        self.assertEqual(len(db.inspect_task()["tasks"]), 2)

    def test_skill_eval_and_approval(self):
        key = self.ready("writer")
        lesson = db.feedback("writer", "Use coral")
        stale = db.feedback("writer", "Use mint")
        command = [sys.executable, "-c", "import sys; print('yes' if 'Use coral' in sys.stdin.read() else 'no')"]
        (self.root / "config.json").write_text(json.dumps({"runtimes":{"opencode":{"command":command}}}))
        scores = worker.evaluate("writer", [dict(goal="colour", contains=["yes"])], lesson)
        self.assertEqual((scores["before"], scores["after"]), (0, 1))
        self.assertNotIn("lesson.writer", db.catalog()["skills"])
        db.decide(lesson, "approve")
        self.assertIn("coral", db.claim(key)["prompt"])
        with self.assertRaises(ValueError):
            db.decide(stale, "approve")

    def test_invalid_runtime_and_unstructured_response(self):
        key = self.ready()
        with patch.object(worker, "run", return_value="not verified"):
            self.assertEqual(worker.work(key), "paused")
        with self.assertRaises(ValueError):
            worker.run({"runtime":"unknown"}, "prompt")

    def test_package(self):
        folder = self.root / "press"
        agent = folder / "agents" / "editor"
        skill = agent / "skills" / "voice"
        skill.mkdir(parents=True)
        (skill / "SKILL.md").write_text("Prefer verbs")
        (agent / "agent.md").write_text("Edit")
        (folder / "team-config.json").write_text(json.dumps(dict(members=[
            dict(ref="editor", memberName="editor", refType="agent")])))
        db.decide(db.propose(relay.package(folder), "import"), "approve")
        self.assertIn("Prefer verbs", db.claim(self.ready("press"))["prompt"])

    def test_stdio(self):
        messages = [dict(id=1, method="initialize"), dict(method="notifications/initialized"),
                    dict(id=2, method="tools/list"), dict(id=3, method="tools/call",
                    params=dict(name="plan", arguments=dict(tasks=[dict(goal="demo")])))]
        raw = "\n".join(json.dumps(dict(m, jsonrpc="2.0")) for m in messages)
        output = subprocess.check_output([sys.executable, "relay.py", "mcp"], input=raw.encode())
        init, tools, task = [json.loads(line)["result"] for line in output.splitlines()]
        self.assertIn("tools", init["capabilities"])
        definitions = {t["name"]: t for t in tools["tools"]}
        self.assertIn("decide", definitions)
        self.assertIn("approve", definitions["decide"]["inputSchema"]["properties"]["action"]["enum"])
        key, = json.loads(task["content"][0]["text"])
        self.assertEqual(db.inspect_task(key)["status"], "pending")

    def test_mcp_in_session_lifecycle(self):
        def call(name, **arguments):
            return json.loads(relay.rpc(dict(method="tools/call", params=dict(
                name=name, arguments=arguments))) ["content"][0]["text"])
        key, = call("plan", tasks=[dict(goal="Add a useful note", team="writer")])
        self.assertEqual(db.inspect_task(key)["status"], "pending")
        self.assertEqual(call("decide", key=key, action="approve"), "ready")
        job = call("claim", task=key)
        self.assertEqual(job["role"], "writer")
        self.assertIn("Goal: Add a useful note", job["prompt"])
        self.assertEqual(call("report", task=key, lease=job["lease"], text="Created and checked note.md", outcome="pass"), "done")
        self.assertEqual(db.inspect_task(key)["history"][-1]["text"], "Created and checked note.md")

    def test_phone_and_peer(self):
        with node.server("127.0.0.1", 0) as http:
            url = "http://127.0.0.1:" + str(http.server_port)
            threading.Thread(target=http.serve_forever, daemon=True).start()
            try:
                (self.root / "config.json").write_text(json.dumps({"peers":{"lab":{"url":url,"key_env":"VELVET_PEER"}}}))
                def board(token, **body):
                    req = urllib.request.Request(url+"/board", json.dumps(body).encode(), {"Authorization":"Bearer "+token})
                    with urllib.request.urlopen(req) as r:
                        return json.load(r)
                with self.assertRaises(urllib.error.HTTPError) as denied:
                    board(http.peer, action="list")
                denied.exception.close()
                with urllib.request.urlopen(url) as r:
                    self.assertIn(b"Velvet Relay", r.read())
                key = node.delegate("lab", "writer", "memo")
                with self.assertRaises(ValueError):
                    node.dispatch(key)
                db.decide(key, "approve")
                node.dispatch(key)
                tasks = board(http.admin, action="list")["tasks"]
                self.assertEqual(len(tasks), 2)
                t, = [row for row in tasks if row["id"] != key]
                self.assertNotIn("receipt", t)
                self.assertEqual(t["status"], "pending")
                board(http.admin, action="approve", id=t["id"])
                job = db.claim(t["id"])
                db.report(t["id"], job["lease"], "delivered", "pass")
                self.assertEqual(node.sync(key)["status"], "done")
                self.assertEqual(db.inspect_task(key)["history"][-1]["text"], "delivered")
            finally:
                http.shutdown()

    @unittest.skipUnless(shutil.which("ffmpeg"), "Optional FFmpeg")
    def test_mp4(self):
        frame, movie = self.root/"frame.png", self.root/"demo.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=blue:s=100x80", "-frames:v", "1", str(frame)], check=True)
        video.render([frame, frame], movie, seconds=0.2)
        subprocess.run(["ffmpeg", "-xerror", "-v", "error", "-i", str(movie), "-f", "null", "-"], check=True)


if __name__ == "__main__":
    unittest.main()
