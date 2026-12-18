import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import install


class Installation(unittest.TestCase):
    def test_project_config_does_not_shadow_global_velvet(self):
        config = json.loads((Path(__file__).parent/"opencode.json").read_text(encoding="utf8"))
        servers = config.get("mcp", {}).get("servers", {})
        self.assertNotIn("velvet", servers)

    def test_open_code_agent_workflow_is_packaged(self):
        command = (Path(__file__).parent/"velvet.md").read_text(encoding="utf8")
        self.assertIn("native `subagent` tool", command)
        self.assertIn("launch up to three separate", command)
        self.assertIn("native subagent tool is missing or denied", command)
        self.assertIn("exact absolute project directory", command)
        self.assertIn("not to invent a path", command)
        self.assertIn("Only `done` means the workflow is complete", command)
        self.assertIn("Read velvet_catalog before planning", command)

    def test_jsonc_splice(self):
        entry = dict(command=["python","relay.py","mcp"])
        for original in ('{}','{"model":"a,//b", /* keep */ "mcp":{}}',
                         '{"mcp":{"servers":{ // keep\n "other":{},}}}',
                         '{"mcp":{"servers":{}}, "provider":{"keep":true}}'):
            updated = install.config_text(original,entry,None)
            self.assertIn('"velvet"', updated)
            self.assertEqual(updated.count("keep"), original.count("keep"))
            self.assertEqual(install.config_text(updated,entry,entry["command"]),updated)
            restored = install.config_text(updated,None,entry["command"])
            self.assertNotIn('"velvet"', restored)
            self.assertEqual(restored.count("keep"),original.count("keep"))

    def test_collision(self):
        with self.assertRaises(ValueError):
            install.config_text('{"mcp":{"servers":{"velvet":{"command":["other"]}}}}',{},None)

    def test_packaged_installer(self):
        with tempfile.TemporaryDirectory(prefix="velvet setup ") as folder:
            home = Path(folder)
            dest = home/"install.py"
            install.build(dest)
            bin_dir = home/".local/bin"
            bin_dir.mkdir(parents=True)
            fake = bin_dir/("opencode.cmd" if os.name=="nt" else "opencode")
            fake.write_text("")
            fake.chmod(0o700)
            config = home/".config/opencode/opencode.json"
            config.parent.mkdir(parents=True)
            config.write_text('{"mcp":{"servers":{"other":{"command":["keep"]}}}}')
            env = dict(os.environ, HOME=folder, USERPROFILE=folder, XDG_CONFIG_HOME=str(home/".config"),
                       PATH=str(bin_dir)+os.pathsep+os.environ["PATH"])
            for _ in range(2):
                subprocess.run([sys.executable,"-I","-"],input=dest.read_bytes(),env=env,cwd=home,
                               check=True,capture_output=True)
            servers = json.loads(config.read_text())["mcp"]["servers"]
            self.assertEqual(servers["other"]["command"],["keep"])
            project = home/"project"
            project.mkdir()
            self.assertTrue(Path(servers["velvet"]["command"][0]).is_absolute())
            self.assertTrue(Path(servers["velvet"]["command"][3]).is_absolute())
            mcp = subprocess.run(servers["velvet"]["command"],input=b'{"id":1,"method":"tools/list"}\n',
                                 env=env,cwd=project,capture_output=True,check=True)
            self.assertIn("plan",[t["name"] for t in json.loads(mcp.stdout)["result"]["tools"]])
            plugin = config.parent/"plugins/velvet-team"
            self.assertEqual(json.loads((plugin/"package.json").read_text())["name"],"velvet-team")
            self.assertTrue((plugin/"gui-experimental.cjs").exists())
            self.assertEqual(json.loads((plugin/"package.json").read_text())["exports"]["./gui-experimental"],"./plugin.toml")
            self.assertTrue((plugin/"init.js").exists() and (plugin/"plugin.toml").exists())
            gui = plugin/"gui-experimental.cjs"
            saved = gui.read_bytes()
            gui.write_bytes(saved+b"\n// local customization\n")
            result = subprocess.run([sys.executable,"-I","-"],input=dest.read_bytes(),env=env,cwd=home,
                                    capture_output=True)
            self.assertNotEqual(result.returncode,0)
            self.assertIn(b"Refusing to overwrite",result.stderr)
            self.assertTrue(gui.read_bytes().endswith(b"// local customization\n"))
            gui.write_bytes(saved)
            subprocess.run([sys.executable,str(home/".local/share/velvet-relay/uninstall.py"),"--remove"],
                           env=env,cwd=home,check=True,capture_output=True)
            self.assertEqual(list(json.loads(config.read_text())["mcp"]["servers"]),["other"])
            self.assertFalse((config.parent/"commands/velvet.md").exists())
            self.assertFalse((plugin/"gui-experimental.cjs").exists())
            self.assertFalse((plugin/"init.js").exists() or (plugin/"plugin.toml").exists())
