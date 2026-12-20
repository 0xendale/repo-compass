"""Exercise the owner entry point in disposable project-local directories."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills/repo-compass-workflow"
COMMAND = [sys.executable, "-I", "-B", "-S", str(SKILL / "scripts/bundle.py")]


class Bundle(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir=ROOT)
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.target = self.work / "shop"
        self.target.mkdir()
        self.paths = ["transport.py", "app.py", "storage.py"]
        for name in self.paths:
            (self.target/name).write_bytes((ROOT/"synthetic-guardrail/shop"/name).read_bytes())

    def call(self, mode, *opts, ok=True, cwd=None, card=None, root=None):
        args = [*COMMAND, "--card", card or SKILL/"assets"/(mode+".json"), *opts]
        if mode == "adopt":
            args.extend(["--root", root or self.target, *self.paths])
        proc = subprocess.run(args, cwd=cwd or self.work, capture_output=True, timeout=5)
        self.assertEqual(proc.returncode == 0, ok, proc.stderr)
        return proc.stdout if ok else proc.stderr

    def token(self, mode):
        return self.call(mode).splitlines()[-1].split()[-1].decode()

    def test_exact_preview_and_exclusive_replay(self):
        for mode in ("init", "adopt"):
            with self.subTest(mode=mode):
                preview = self.call(mode)
                dest = self.work/mode
                self.assertFalse(dest.exists())
                args = ("--reviewed", self.token(mode), "--out", mode)
                self.call(mode, *args)
                files = {p.name: p.read_bytes() for p in dest.iterdir()}
                self.assertEqual(set(files), {"SPEC.md","REVIEW.json","HANDOFF.md"})
                policy = json.loads(files["REVIEW.json"])
                self.assertFalse(policy["approved"])
                self.assertIsNone(policy["trusted_runner"])
                self.assertIsNone(policy["results"])
                h = hashlib.sha256()
                for name, data in sorted(files.items()):
                    h.update(name.encode()+b"\0"+len(data).to_bytes(8,"big")+data)
                rendered = b"".join(b"--- "+n.encode()+b" ---\n"+files[n]
                                    for n in ("SPEC.md","REVIEW.json","HANDOFF.md"))
                self.assertEqual(preview, rendered+b"Preview SHA-256 "+h.hexdigest().encode()+b"\n")
                self.assertIn(b"FileExistsError", self.call(mode, *args, ok=False))
                self.assertEqual(files, {p.name:p.read_bytes() for p in dest.iterdir()})

    def test_stale_uncited_bytes(self):
        token = self.token("adopt")
        with (self.target/"app.py").open("ab") as f:
            f.write(b"\n# changed after review\n")
        error = self.call("adopt","--reviewed",token,"--out","stale",ok=False)
        self.assertIn(b"mismatch", error)
        self.assertFalse((self.work/"stale").exists())

    def test_changed_card_and_injected_approval(self):
        token = self.token("init")
        spec = json.loads((SKILL/"assets/init.json").read_bytes())
        path = self.work/"card.json"
        spec["rule"] = "different"
        path.write_text(json.dumps(spec))
        self.assertIn(b"mismatch", self.call("init","--reviewed",token,"--out","pack",card=path,ok=False))
        spec["approved"] = True
        path.write_text(json.dumps(spec))
        self.assertIn(b"unexpected card fields", self.call("init",card=path,ok=False))
        self.assertFalse((self.work/"pack").exists())

    def test_paths_and_links(self):
        link = self.work/"link"
        link.symlink_to(self.target, target_is_directory=True)
        token = self.token("adopt")
        for out in ("link", "shop/bundle", "../other", str(self.work/"absolute")):
            self.call("adopt","--reviewed",token,"--out",out,ok=False)
        self.call("adopt", root=link, ok=False)
        self.call("adopt","--reviewed",token,"--out","inside",cwd=self.target,ok=False)
        self.assertEqual(sorted(self.paths), sorted(p.name for p in self.target.iterdir()))
        file = self.target/"app.py"
        file.unlink()
        file.symlink_to(self.target/"storage.py")
        self.call("adopt",ok=False)

    def test_prerequisites_are_pending_and_bound_to_preview(self):
        card = json.loads((SKILL/"assets/adopt.json").read_bytes())
        path = self.work/"card.json"
        card["check_prerequisites"] = {"T01": ["Use the fixture pack matching the revision."]}
        path.write_text(json.dumps(card))
        preview = self.call("adopt", card=path)
        self.assertIn(b"Use the fixture pack matching the revision.", preview)
        self.assertIn(b"    public-output: prerequisites not documented.", preview)
        token = preview.splitlines()[-1].split()[-1].decode()
        self.call("adopt", "--reviewed", token, "--out", "pack", card=path)
        policy = json.loads((self.work/"pack/REVIEW.json").read_bytes())
        self.assertEqual(policy["check_prerequisites"], card["check_prerequisites"])
        self.assertEqual(policy["baseline"], "not run")
        self.assertIsNone(policy["results"])
        self.assertFalse(policy["approved"])
        card["check_prerequisites"]["T01"] = ["Different fixture revision."]
        path.write_text(json.dumps(card))
        self.assertIn(b"mismatch", self.call("adopt", "--reviewed", token, "--out",
                                            "changed", card=path, ok=False))

    def test_invalid_prerequisites_and_injected_result(self):
        card = json.loads((SKILL/"assets/adopt.json").read_bytes())
        path = self.work/"card.json"
        for invalid in ({"invented-check": ["fixture"]}, {"T01": []},
                        {"T01": "fixture"}, {"T01": [" "]},
                        {"T01": {"status": "pass"}}, None):
            with self.subTest(invalid=invalid):
                card["check_prerequisites"] = invalid
                path.write_text(json.dumps(card))
                self.assertIn(b"prerequisite", self.call("adopt", card=path, ok=False))

    def test_digest_required(self):
        self.call("init","--out","pack",ok=False)
        self.call("init","--reviewed","0"*64,"--out","pack",ok=False)
        self.assertFalse((self.work/"pack").exists())


if __name__ == "__main__":
    unittest.main()
