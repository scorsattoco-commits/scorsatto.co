import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HELPER = Path(__file__).with_name("publish_automation_reports.py")
PANEL = "previews/automacoes/painel-relatorios-diarios.html"


class PublishReportsTest(unittest.TestCase):
    def test_concurrent_reports_are_merged_and_dashboard_regenerated(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            env = dict(os.environ, GIT_AUTHOR_NAME="Test", GIT_AUTHOR_EMAIL="test@example.test", GIT_COMMITTER_NAME="Test", GIT_COMMITTER_EMAIL="test@example.test", GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull)

            def git(cwd, *args):
                return subprocess.run(["git", *args], cwd=cwd, env=env, check=True, capture_output=True, text=True)

            remote = root / "remote.git"
            git(root, "init", "--bare", str(remote))
            first = root / "first"
            git(root, "clone", str(remote), str(first))
            git(first, "checkout", "-b", "gh-pages")
            (first / "scripts").mkdir()
            (first / "scripts/generate_cloud_automation_report.py").write_text("from pathlib import Path\nPath('" + PANEL + "').write_text(Path('sizes.txt').read_text() + Path('scan.txt').read_text())\n", encoding="utf-8")
            (first / PANEL).parent.mkdir(parents=True)
            for name in ("sizes.txt", "scan.txt", PANEL):
                (first / name).write_text("old\n", encoding="utf-8")
            git(first, "add", ".")
            git(first, "commit", "-m", "baseline")
            git(first, "push", "-u", "origin", "gh-pages")
            second = root / "second"
            git(root, "clone", "--branch", "gh-pages", str(remote), str(second))
            (first / "sizes.txt").write_text("sizes-new\n", encoding="utf-8")
            (first / PANEL).write_text("sizes-panel\n", encoding="utf-8")
            git(first, "add", ".")
            git(first, "commit", "-m", "sizes")
            git(first, "push")
            (second / "scan.txt").write_text("scan-new\n", encoding="utf-8")
            (second / PANEL).write_text("scan-panel\n", encoding="utf-8")
            git(second, "add", ".")
            git(second, "commit", "-m", "scan")
            result = subprocess.run([sys.executable, str(HELPER)], cwd=second, env=env, capture_output=True, text=True)
            self.assertEqual(0, result.returncode, result.stdout + result.stderr)
            self.assertEqual("sizes-new\nscan-new\n", (second / PANEL).read_text())
            self.assertEqual(git(second, "rev-parse", "HEAD").stdout, git(root, "--git-dir=" + str(remote), "rev-parse", "gh-pages").stdout)


if __name__ == "__main__":
    unittest.main()
