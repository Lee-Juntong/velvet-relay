import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import board
import project
import relay


class Mobile(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.a, self.b = self.root/"first project", self.root/"second"
        self.a.mkdir()
        self.b.mkdir()
        for ctx in (patch("pathlib.Path.home", return_value=self.root),
                    patch.dict(os.environ, VELVET_HOME=str(self.root/"board")),
                    patch("pathlib.Path.cwd", return_value=self.a)):
            ctx.start()
            self.addCleanup(ctx.stop)

    def test_project_choice(self):
        path = self.a/".opencode/opencode.jsonc"
        path.parent.mkdir()
        original = b'\xef\xbb\xbf{ // keep\r\n "experimental":{"mcp_apps":false, "other":true,}, }'
        path.write_bytes(original)
        for _ in range(2):
            project.mobile("enable", self.a)
        self.assertEqual(path.read_bytes(), original.replace(b"false", b"true"))
        self.assertTrue(project.enabled())
        self.assertIn("disabled", project.mobile("status", self.b))
        self.assertEqual(list(self.b.iterdir()), [])
        self.assertFalse((self.root/".config").exists())
        project.mobile("disable", self.a)
        self.assertEqual(path.read_bytes(), original)
        self.assertFalse(project.enabled())
        project.mobile("enable", self.b)
        project.mobile("disable", self.b)
        self.assertFalse((self.b/".opencode/opencode.jsonc").exists())

    def test_preserve_other_apps_and_user_edits(self):
        path = self.a/".opencode/opencode.json"
        path.parent.mkdir()
        for raw in ['{"experimental":{"mcp_apps":true}}', '{}']:
            path.write_text(raw)
            project.mobile("enable", self.a)
            if raw == '{}':
                path.write_text(path.read_text()+' ')
            before = path.read_bytes()
            project.mobile("disable", self.a)
            self.assertEqual(path.read_bytes(), before)
        for bad in ['{', '{"experimental":1}', '{"x":0,"x":1}', '{"experimental":{"mcp_apps":"false"}}']:
            path.write_text(bad)
            with self.assertRaises(ValueError):
                project.mobile("enable", self.a)
            self.assertEqual(path.read_text(), bad)
        with self.assertRaises(ValueError):
            project.mobile("enable", self.root)

    def plan(self, name):
        return relay.rpc(dict(method="tools/call", params=dict(name="plan",arguments=dict(
            tasks=[dict(goal=name, role="writer", coordinator="ses_test")]))))

    def test_card_discovery(self):
        self.assertNotIn("_meta", relay.tool_schema(board.plan))
        self.assertNotIn("_meta", self.plan("no card"))
        project.mobile("enable", self.a)
        self.assertEqual(relay.tool_schema(board.plan)["_meta"]["ui"]["resourceUri"],relay.VIEW)
        self.assertEqual(relay.rpc(dict(method="resources/list"))["resources"][0]["mimeType"], relay.MIME)
        self.assertIn("ui/initialize",relay.team_resource(relay.VIEW)["text"])
        project.mobile("disable", self.a)
        with self.assertRaises(ValueError):
            relay.team_resource(relay.VIEW)

    @patch("node.families")
    def test_summary_scope(self, families):
        project.mobile("enable",self.a)
        families.return_value = [[dict(title="Review",role="Coordinator",state="Active")]]
        reply = self.plan("核对发票")
        self.plan("unrelated task")
        key, = json.loads(reply["content"][0]["text"])
        uri = reply["_meta"]["velvetTeam"]
        def read():
            result = relay.rpc(dict(method="resources/read",params=dict(uri=uri)))["contents"][0]["text"]
            for secret in ("raw evidence","unrelated",key,"ses_test","lease"):
                self.assertNotIn(secret,result)
            return json.loads(result)
        self.assertIn("待批准",read()["summary"])
        for result, status in [("缺少附件","block"),("金额一致","pass")]:
            board.decide(key,"approve")
            claim = relay.rpc(dict(method="tools/call",params=dict(name="claim",arguments=dict(task=key))))
            job = json.loads(claim["content"][0]["text"])
            self.assertIn(self.a.name,job["prompt"])
            self.assertEqual(read()["tasks"][0]["result"],"")
            board.report(key, job["lease"], "raw evidence", status, summary=result)
            self.assertEqual(read()["tasks"][0]["result"],result)
            self.assertFalse(read()["finished"])
        families.return_value[0][0]["state"]="Succeeded"
        self.assertTrue(read()["finished"])
        families.return_value=None
        self.assertFalse(read()["finished"])
        self.assertIn("warning",read())
        for bad in ("file:///a", "ui://velvet/team/"+"0"*32, None):
            with self.assertRaises(ValueError):
                relay.team_resource(bad)

    def test_cancel_is_not_success(self):
        self.assertEqual(relay.recap([dict(goal="Draft",status="cancelled")])["summary"],
                         "0 of 1 complete · 1 cancelled")

    def test_reenable_after_local_edits(self):
        path = self.a/".opencode/opencode.json"
        path.parent.mkdir()
        original = b'{"experimental":{"mcp_apps":false}}'
        edited = b'{"model":"keep","experimental":{"mcp_apps":false}}'
        path.write_bytes(original)
        project.mobile("enable", self.a)
        path.write_bytes(edited)
        project.mobile("enable", self.a)
        project.mobile("disable", self.a)
        self.assertEqual(path.read_bytes(), edited)
        backups = [f.read_bytes() for f in project.marker(self.a).parent.glob("*.bak")]
        self.assertCountEqual(backups, [original,edited])

    def test_documentation(self):
        import install
        root = Path(__file__).parent
        doc = (root/"DEV.md").read_text("utf8")
        for filename in ["DEV.md","docs/CHAT_SUMMARY.md","team.html","opencode-plugin/plugin.toml","opencode-plugin/package.json"]:
            self.assertIn(install.VERSION,(root/filename).read_text("utf8"))
        self.assertEqual(relay.rpc(dict(method="initialize"))["serverInfo"]["version"],install.VERSION)
        rows = [r.split("|")[1:-1] for r in doc.splitlines() if r.startswith("| ")][2:]
        self.assertGreaterEqual(len(rows),18)
        tests = "\n".join(p.read_text("utf8") for p in root.glob("test_*.py"))
        for row in rows:
            feature,owner,status,evidence,limit = map(str.strip,row)
            self.assertTrue(feature and owner and limit)
            self.assertIn(status,("Verified","Partial","Missing","Untested"))
            self.assertTrue((root/evidence).is_file() or "def "+evidence+"(" in tests, evidence)
