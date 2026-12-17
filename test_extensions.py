"""Integration and fault tests for optional workflow extensions."""
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import board
import packages
import worker
import bridges
import creator
import teams


class Extensions(unittest.TestCase):
    def test_skill_creator_requires_review(self):
        with patch.object(creator, "run", return_value='{"lesson":"Write simply","reason":"Clarity"}'):
            key = creator.suggest("writer", "Be clear")
        self.assertNotIn("lesson.writer", board.catalog()["skills"])
        board.decide(key, "approve")
        self.assertEqual(board.catalog()["skills"]["lesson.writer"], "Write simply")

    def test_autobyteus_protocol(self):
        from contextlib import nullcontext
        from types import SimpleNamespace
        from unittest.mock import MagicMock
        socket = MagicMock()
        socket.__iter__.return_value = iter(json.dumps(dict(type=kind,payload=payload)) for kind,payload in [
            ("AGENT_STATUS",dict(status="idle")),
            ("SEGMENT_END",dict(item=dict(type="agentMessage",text="ready"))),
            ("AGENT_STATUS",dict(status="idle"))])
        client = SimpleNamespace(connect=lambda *args,**kwargs: nullcontext(socket))
        def respond(req, **kwargs):
            body=json.loads(req.data)
            if "createAgentRun" in body["query"]:
                self.assertFalse(body["variables"]["i"]["autoExecuteTools"])
                data=dict(createAgentRun=dict(success=True,runId="a"))
            else:
                self.assertEqual(body["variables"]["id"],"a")
                data=dict(terminateAgentRun=dict(success=True))
            import io
            return io.BytesIO(json.dumps(dict(data=data)).encode())
        adapter=dict(definition="writer",workspace="/tmp",server="http://localhost")
        with patch.dict(sys.modules, {"websockets.sync.client":client}), patch("urllib.request.urlopen", side_effect=respond) as calls:
            self.assertEqual(bridges.autobyteus(adapter,"hello","m"), "ready")
            self.assertEqual(calls.call_count,2)
        self.assertEqual(json.loads(socket.send.call_args.args[0])["payload"]["content"], "hello")

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        env = patch.dict(os.environ, VELVET_HOME=tmp.name)
        env.start()
        self.addCleanup(env.stop)

    def install(self):
        board.decide(board.propose(packages.package("examples/conditional.json"), "route"), "approve")
        task, = board.plan([dict(team="greetings", goal="demo")])
        board.decide(task, "approve")
        return task

    def test_conditional_route(self):
        key = self.install()
        job = board.claim(key)
        self.assertIn("Every draft", job["prompt"])
        for outcome in ("next", "revise"):
            with self.assertRaises(ValueError):
                board.report(key, job["lease"], "draft", outcome, target="writer")
        board.report(key, job["lease"], "draft", "next", target="proofreader")
        with patch.object(worker, "run", side_effect=["NEXT author","NEXT proofreader","ok\nPASS"]):
            self.assertEqual(worker.work(key), "done")
        self.assertEqual(board.inspect_task(key)["steps"], ["author","proofreader"]*2)

    def test_loop_pauses(self):
        key = self.install()
        with patch.object(worker, "run", side_effect=["NEXT proofreader","NEXT author"]*6):
            self.assertEqual(worker.work(key), "paused")
        board.decide(key, "approve")
        self.assertEqual(board.claim(key)["role"], "author")

    def test_high_risk_and_stale_lease(self):
        key, = board.plan([dict(goal="sensitive", small=True, high_risk=True)])
        self.assertIn("architect", board.inspect_task(key)["steps"])
        board.decide(key, "approve")
        def cancel(*args):
            board.decide(key, "cancel")
            return "PASS"
        with patch.object(worker, "run", side_effect=cancel):
            self.assertEqual(worker.work(key), "cancelled")

    def test_org(self):
        org = self.root/"agent-orgs"/"studio2"
        org.mkdir(parents=True)
        members = []
        for name in ["a","b"]:
            folder = org/"agents"/name
            folder.mkdir(parents=True)
            (folder/"agent.md").write_text("Check evidence")
            members.append(dict(memberName=name,refType="agent",refScope="org_local",ref="owner:"+name))
        edge = {"from":"/a","to":"/b","rules":["Verify receipt"]}
        (org/"org-config.json").write_text(json.dumps(dict(members=members,handoffs=[edge])))
        board.decide(board.propose(packages.package(org),"test"),"approve")
        parent, = board.plan([dict(goal="first",team="studio2.a")])
        child = board.handoff(parent,"verify","studio2.b","studio2")
        self.assertIn("Verify receipt",board.inspect_task(child)["history"][0]["text"])
        with self.assertRaises(ValueError):
            board.handoff(child,"no route","studio2.a","studio2")

    def test_http_runtime(self):
        class Model(BaseHTTPRequestHandler):
            def log_message(self, *args): pass
            def do_POST(self):
                data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps({"choices":[{"message":{"content":data["model"]+" PASS"}}]}).encode())
        with ThreadingHTTPServer(("127.0.0.1",0),Model) as server:
            url = f"http://127.0.0.1:{server.server_port}/v1/chat/completions"
            threading.Thread(target=server.handle_request,daemon=True).start()
            (self.root/"config.json").write_text(json.dumps({"runtimes":{"stub":{"url":url}}}))
            self.assertEqual(worker.run(dict(runtime="stub", model="local"),"test"),"local PASS")

    def test_acp_denies_unattended_permissions(self):
        fixture = self.root/"acp.py"
        fixture.write_text("""import json
def send(**fields): print(json.dumps(fields),flush=True)
for response in [{"protocolVersion":1},{"sessionId":"s"}]:
    event=json.loads(input())
    send(id=event["id"],result=response)
event=json.loads(input())
send(id=44,method="session/request_permission",params={})
assert json.loads(input())["result"]["outcome"]["outcome"]=="cancelled"
send(method="session/update",params={"update":{"sessionUpdate":"agent_message_chunk","content":{"type":"text","text":"PASS"}}})
send(id=event["id"],result={"stopReason":"end_turn"})
""")
        result = bridges.invoke("grok",dict(command=[sys.executable,str(fixture)]),"Hello",None)
        self.assertEqual(result,"PASS")

    def test_import_fails_closed(self):
        (self.root/"team-config.json").write_text(json.dumps(dict(members=[dict(memberName="bad",ref="../outside")])))
        with self.assertRaises(ValueError):
            packages.package(self.root)
        with self.assertRaises(ValueError):
            teams.merge(teams.DEFAULT,{"flows":{"software":{"designer":{"intruder":["go"]}}}})

    def test_mobile_demo_does_not_expose_credentials(self):
        import node
        import urllib.request
        with node.server("127.0.0.1",0) as server:
            threading.Thread(target=server.handle_request,daemon=True).start()
            with urllib.request.urlopen(f"http://127.0.0.1:{server.server_port}/?demo") as r:
                html=r.read().decode()
                self.assertIn("Offline demo",html)
                self.assertNotIn(server.admin,html)
