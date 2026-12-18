"""Loopback and failure tests. No external peers or models are used."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

import board
import node
import transfer
import relay


class Transfers(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(folder.name)
        env = patch.dict(os.environ, VELVET_HOME=".velvet", VELVET_PEER="p"*32, VELVET_ADMIN="a"*32)
        env.start()
        self.addCleanup(env.stop)
        board.home().mkdir()
        Path("input.txt").write_bytes(b"input")
        Path("out.bin").write_bytes(b"\x00\xff")
        self.address(node.server("127.0.0.1", 0))

    def address(self, server):
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        threading.Thread(target=server.serve_forever, kwargs={"poll_interval": .02}, daemon=True).start()
        peer = dict(url="http://127.0.0.1:"+str(server.server_port), key_env="VELVET_PEER")
        (board.home()/"config.json").write_text(json.dumps({"peers":{"lab":peer}}))

    def proposal(self):
        task = node.delegate("lab", "writer", "Make a file", ["input.txt"])
        board.decide(task, "approve")
        return task

    def test_operator_approval_both_ends(self):
        outgoing = node.delegate("lab", "writer", "Evaluate", ["input.txt"])
        incoming = node.receive(dict(team="writer", goal="Read"))["id"]
        for key in (outgoing, incoming):
            response = relay.rpc(dict(method="tools/call", params=dict(name="decide",
                                 arguments=dict(key=key, action="approve"))))
            self.assertTrue(response["isError"])
            self.assertEqual(board.inspect_task(key)["status"], "pending")

    def test_roundtrip(self):
        key = self.proposal()
        node.dispatch(key)
        remote, = [r for r in board.inspect_task()["tasks"] if r["id"] != key]
        self.assertEqual(remote["status"], "pending")
        self.assertEqual(Path(remote["attachments"][0]["path"]).read_bytes(), b"input")
        self.assertNotIn("ref", board.inspect_task(key))
        self.assertNotIn("receipt", remote)
        rid = remote["id"]
        with self.assertRaises(ValueError):
            node.publish(rid, ["out.bin"])
        board.decide(rid, "approve")
        job = board.claim(rid)
        node.publish(rid, ["out.bin"])
        self.assertEqual(node.sync(key)["files"], [])
        Path("out.bin").write_bytes(b"later")
        board.report(rid, job["lease"], "Delivered", "pass")
        result = node.sync(key)
        self.assertEqual(result, node.sync(key))
        self.assertEqual(set(result), {"status","history","files"})
        path = Path(result["files"][0]["path"])
        self.assertEqual(path.read_bytes(), b"\x00\xff")
        self.assertEqual(Path("out.bin").read_bytes(), b"later")
        path.write_bytes(b"local change")
        with self.assertRaises(ValueError):
            node.sync(key)
        self.assertEqual(path.read_bytes(), b"local change")

    def test_delivery_retry(self):
        key = self.proposal()
        def lose_reply(peer, data, expected):
            result = node.receive(data)
            if "request" in data:
                raise TimeoutError()
            return result
        with patch.object(node, "call", side_effect=lose_reply), self.assertRaises(TimeoutError):
            node.dispatch(key)
        board.decide(key, "approve")
        node.dispatch(key)
        self.assertEqual(len(board.inspect_task()["tasks"]), 2)
        self.assertEqual(node.sync(key)["status"], "pending")

    def test_reject_changed_and_unsafe(self):
        key = self.proposal()
        Path("input.txt").write_bytes(b"changed")
        with self.assertRaises(ValueError):
            node.dispatch(key)
        self.assertEqual(board.inspect_task(key)["status"], "paused")
        for value in ["../private", ".env", ".velvet/config.json", "data.pem", "con.txt", "a:b",
                      "dir/../../file", str(Path("input.txt").absolute())]:
            with self.subTest(path=value), self.assertRaises(ValueError):
                transfer.select([value])
        packet = transfer.encode(transfer.select(["input.txt"]))[0]
        for files in [[dict(packet,name="../path")], [dict(packet,data="YQ==")],
                      [packet,dict(packet,name="INPUT.TXT")], [packet]*9]:
            with self.assertRaises(ValueError):
                node.receive(dict(team="writer",goal="no",files=files))
        self.assertEqual(len(board.inspect_task()["tasks"]), 1)
        Path("big").write_bytes(b"x"*transfer.LIMIT)
        with self.assertRaises(ValueError):
            transfer.select(["big","input.txt"])

    def test_links(self):
        os.link("input.txt","hardlink")
        with self.assertRaises(ValueError):
            transfer.select(["hardlink"])
        Path("hardlink").unlink()
        try:
            Path("linked").symlink_to("input.txt")
        except OSError:
            if os.name != "nt":
                raise
            # Standard Windows users can usually create directory junctions without developer mode.
            import subprocess
            Path("other").mkdir()
            subprocess.run(["powershell","-NoProfile","-Command",
                "New-Item -ItemType Junction -Path '.velvet/transfers' -Target (Resolve-Path other) | Out-Null"],
                check=True)
        else:
            with self.assertRaises(ValueError):
                transfer.select(["linked"])
            (board.home()/"transfers").symlink_to(Path.cwd(),target_is_directory=True)
        with self.assertRaises(ValueError):
            transfer.store("a"*12,"results",transfer.encode(transfer.select(["input.txt"])))

    def test_no_redirect(self):
        seen = []
        class Redirect(BaseHTTPRequestHandler):
            def do_POST(self):
                seen.append(self.path)
                self.send_response(302)
                self.send_header("Location","/elsewhere")
                self.end_headers()
            do_GET = do_POST
            def log_message(self,*args):
                pass
        self.address(ThreadingHTTPServer(("127.0.0.1",0),Redirect))
        with self.assertRaises(ValueError):
            node.call("lab",{})
        self.assertEqual(seen,["/peer"])
