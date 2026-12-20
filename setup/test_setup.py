"""Owner operations are the test seam, including actual copy and reread."""
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from lifecycle import Session
from notes import Notes


class Journey(unittest.TestCase):
    def start(self, mode):
        tmp = tempfile.TemporaryDirectory(dir=HERE)
        self.addCleanup(tmp.cleanup)
        s = Session(Notes(mode), Path(tmp.name)/"pilot")
        plan = s.plan()
        self.assertFalse(s.root.exists())
        with self.assertRaises(ValueError):
            s.apply("not reviewed")
        self.assertFalse(s.root.exists())
        s.apply(plan["digest"])
        with self.assertRaises(FileExistsError):
            s.apply(plan["digest"])
        return s

    def test_owner_journey(self):
        for mode in ("init", "adopt"):
            with self.subTest(mode=mode):
                s = self.start(mode)
                self.assertTrue((s.root/"AGENTS.md").is_file())
                self.assertEqual(s.check()["decision"], "REJECT")
                (s.root/s.recipe.edit).write_text('def key(note: str) -> str:\n    return note.strip().casefold()\n')
                self.assertEqual(s.check()["decision"], "PASS")


    def test_stale_and_protected(self):
        s = self.start("init")
        early = s.check()
        path = s.root/s.recipe.edit
        path.write_text("import os\n")
        self.assertEqual(s.check()["feedback"][0]["check"], "N1")
        self.assertEqual(s.check(early)["decision"], "BLOCK")
        path.write_text("def key(note: str) -> str: return note.strip().lower()")
        wrong = s.check()
        self.assertEqual(wrong["checks"]["N2"]["status"], "pass")
        self.assertEqual(wrong["feedback"][0]["check"], "oracle")
        self.assertEqual(s.check(dict(wrong,decision="PASS"))["decision"], "BLOCK")
        for name in ("AGENTS.md", "test_notes.py", "bundle.py", "oracle.py", ".gitignore"):
            path = s.root/name
            path.write_text("weaken")
            self.assertEqual(s.check()["decision"], "BLOCK")
            if name in s.files:
                path.write_text(s.files[name])
            else:
                path.unlink()
        (s.root/"test_notes.py").unlink()
        self.assertEqual(s.check()["decision"], "BLOCK")

    def test_missing_and_linked_scope(self):
        tmp = tempfile.TemporaryDirectory(dir=HERE)
        self.addCleanup(tmp.cleanup)
        s = Session(Notes("init"), Path(tmp.name)/"absent")
        s.approved = s.plan()["digest"]
        self.assertEqual(s.check()["decision"], "BLOCK")
        s.apply(s.approved)
        (s.root/"alternate").symlink_to(s.root/s.recipe.edit)
        self.assertEqual(s.check()["decision"], "BLOCK")

    def test_no_setup_or_skipped_checks(self):
        s = self.start("init")
        s.approved = None
        self.assertEqual(s.check()["decision"], "BLOCK")
        s.approved = s.plan()["digest"]
        s.recipe.verify = lambda *_: ({"N1": {"status":"pass"}}, [])
        self.assertEqual(s.check()["decision"], "BLOCK")
        self.assertRaises(ValueError, Session, Notes("init"), s.root/"..")

if __name__ == "__main__":
    unittest.main()
