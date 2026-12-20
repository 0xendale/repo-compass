"""Exercise the local installer with disposable homes and real CLI dispatch."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent
CLI = ROOT / "cli.mjs"


class Install(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=ROOT)
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.project = self.home / "sample project"
        self.project.mkdir()
        self.codex = self.home / ".agents/skills/repo-compass"
        self.claude = self.home / ".claude/skills/repo-compass"
        self.env = dict(PATH=os.environ["PATH"], HOME=str(self.home), GIT_CONFIG_NOSYSTEM="1")

    def call(self, *args, ok=True):
        p = subprocess.run(["node", CLI, *args], cwd=self.project, env=self.env,
                           text=True, capture_output=True, timeout=20)
        self.assertEqual(p.returncode == 0, ok, p.stderr)
        return p.stdout

    def test_both_and_settings(self):
        settings = self.home / ".claude/settings.json"
        settings.parent.mkdir()
        settings.write_text('{"hooks":{"Stop":[]}}')
        opts = ["--host","both"]
        self.call("install", *opts, "--dry-run")
        self.assertFalse(self.claude.exists() or self.codex.exists())
        self.call("install", *opts)
        self.assertIn("disable-model-invocation: true", (self.claude/"SKILL.md").read_text())
        self.assertIn("allow_implicit_invocation: false", (self.codex/"agents/openai.yaml").read_text())
        self.assertIn("Unchanged", self.call("install", *opts))
        meta = self.codex/".repo-compass.json"
        old = json.loads(meta.read_text())
        old["version"] = "0.0.1"
        meta.write_text(json.dumps(old))
        self.call("update", *opts)
        self.assertEqual(json.loads(meta.read_text())["version"], self.call("--version").strip())
        self.call("uninstall", *opts)
        self.assertFalse(self.claude.exists() or self.codex.exists())
        self.assertEqual(settings.read_text(),'{"hooks":{"Stop":[]}}')

    def test_project_scope(self):
        opts = ["--host","claude","--project",str(self.project)]
        self.call("install", *opts)
        self.assertTrue((self.project/".claude/skills/repo-compass/SKILL.md").exists())
        self.assertFalse(self.claude.exists() or self.codex.exists())
        self.call("uninstall", *opts)
        self.assertFalse((self.project/".claude/skills/repo-compass").exists())

    def test_preflight_conflicts(self):
        self.claude.mkdir(parents=True)
        (self.claude/"SKILL.md").write_text("mine")
        self.call("install","--host","both",ok=False)
        self.assertFalse(self.codex.exists())
        self.assertEqual((self.claude/"SKILL.md").read_text(),"mine")

    def test_explicit_migration(self):
        self.call("install", "--host", "both")
        for dest in (self.codex, self.claude):
            dest.rename(dest.with_name("compass"))
        self.call("update", "--from-compass", "--host", "both", "--dry-run")
        self.assertFalse(self.codex.exists() or self.claude.exists())
        self.call("update", "--from-compass", "--host", "both")
        for dest in (self.codex, self.claude):
            self.assertIn("name: repo-compass", (dest/"SKILL.md").read_text())
            self.assertFalse(dest.with_name("compass").exists())

    def test_old_name_is_preserved(self):
        legacy = self.codex.with_name("compass")
        legacy.mkdir(parents=True)
        (legacy/"SKILL.md").write_text("unrelated")
        self.call("update", "--from-compass", "--host", "codex", ok=False)
        self.call("install", "--host", "codex")
        self.call("update", "--from-compass", "--host", "codex", ok=False)
        self.call("uninstall", "--host", "codex")
        self.assertEqual((legacy/"SKILL.md").read_text(), "unrelated")

    def test_local_changes(self):
        self.call("install","--host","codex")
        (self.codex/"SKILL.md").write_text("local notes")
        for action in ("install","update","uninstall"):
            self.call(action,"--host","codex",ok=False)
        self.assertEqual((self.codex/"SKILL.md").read_text(),"local notes")

    def test_linked_destination(self):
        (self.home/".agents").symlink_to(self.project, target_is_directory=True)
        self.call("install","--host","codex",ok=False)
        self.assertFalse((self.project/"skills").exists())

    def test_owner_and_hook_preview(self):
        def git(*args):
            subprocess.run(["git","-c","user.name=Test","-c","user.email=test@example.invalid",*args],
                           cwd=self.project, env=self.env, check=True)
        git("init","-q","--template=")
        git("commit","-qm","empty","--allow-empty")
        self.assertTrue(json.loads(self.call("doctor"))["checks"]["ordinary_clone_root"])
        self.assertIn("digest",json.loads(self.call("adopt")))
        digest = json.loads(self.call("init"))["digest"]
        self.assertFalse((self.project/".compass").exists())
        self.call("apply","--init","--reviewed",digest)
        hook = json.loads(self.call("hook","--reviewed",digest))
        self.assertEqual(list(hook["hooks"]),["PreToolUse"])
        self.assertFalse((self.project/".claude").exists())
        self.assertFalse((self.home/".claude").exists())
        check = json.loads(self.call("check","--reviewed",digest,"--model","fixture",ok=False))
        self.assertEqual(check["failure"]["rule"],"no added test")


if __name__ == "__main__":
    unittest.main()
