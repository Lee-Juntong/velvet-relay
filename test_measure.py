import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import measure


class SizeBudget(unittest.TestCase):
    def test_new_runtime_and_build_files_are_counted_by_default(self):
        for name in ("worker.py", "opencode-plugin/gui/init.js", "capture.cjs", "install.py", "team.html",
                     "mobile/ios/simulator.sh", "mobile/android/build.ps1", "Dockerfile", ".dockerignore",
                     "velvet.md", "plugin.toml", "package.json", "src/新功能.zig", "bin/start", "runner.testable.ts"):
            self.assertTrue(measure.included(name), name)

    def test_no_tests_docs_media_or_measurement_tools(self):
        for name in ("docs/guide.html", "README.md", "GUIDE.md", "tests/setup.py", "src/__tests__/a.ts",
                     "test_gui.cjs", "test_relay.py", "src/board.test.js", "lib/queue.spec.ts", "app_test.go",
                     "cover.jpg", "demo.mp4", ".github/workflows/check.yml", "examples/shots.json",
                     "measure.py", "live_check.py", "check_parallel.py"):
            self.assertFalse(measure.included(name), name)

    # Windows can drop empty GIT_CONFIG_VALUE_* entries when a test restores os.environ.
    @patch.dict("os.environ", GIT_CONFIG_COUNT="0")
    def test_only_tracked_text_including_blank_lines_and_no_final_newline(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            (root/"运行 app.py").write_bytes(b"# comment\r\n\r\nmain()")
            (root/"asset.bin").write_bytes(b"binary\0blob")
            subprocess.run(["git", "add", "--", "运行 app.py", "asset.bin"], cwd=root, check=True)
            (root/"untracked.py").write_bytes(b"extra()")
            self.assertEqual(list(measure.counts(root)), [("运行 app.py", 3)])

    @patch("builtins.print")
    def test_exact_one_percent_and_empty_check(self, _):
        for lines, status in ((0, 1), (4621, 0), (4622, 1)):
            with patch.object(measure, "counts", return_value=[("main.py", lines)]):
                self.assertEqual(measure.main([]), status)
