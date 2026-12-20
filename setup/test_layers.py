"""Additional operator tests on independent copies. Keep the original suite intact."""
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import unittest
import test_workspace


class Review(unittest.TestCase):
    setUp = test_workspace.Workspace.setUp
    git = test_workspace.Workspace.git
    call = test_workspace.Workspace.call
    apply = test_workspace.Workspace.apply
    check = test_workspace.Workspace.check
    passing = test_workspace.Workspace.passing

    def node(self):
        files = {"AGENTS.md": "Run npm run test\n", "tests/fee.cjs": "require('../src/fee.cjs')\n",
                 "src/fee.cjs": "module.exports=1\n",
                 "package.json": '{"scripts":{"test":"node tests/fee.cjs"}}'}
        for name, text in files.items():
            path = self.repo/name
            path.parent.mkdir(exist_ok=True)
            path.write_text(text)
        plan = self.apply()
        for name, text in files.items():
            self.assertEqual((self.repo/name).read_bytes(), text.encode())
        return plan

    def committed(self, action):
        self.node()
        name = "tests/fee.cjs"
        if action == "edit":
            (self.repo/name).write_text("// disabled\n")
        elif action == "delete":
            self.git("rm", name)
        else:
            self.git("mv", name, "src/moved.cjs")
        self.git("commit", "-qam", action)
        for phase in ("original", "renewed"):
            if phase == "renewed":
                (self.repo/".compass").rename(self._root/"archive")
                plan = self.call("plan")
                self.auth = ["--reviewed", plan["digest"]]
                self.assertEqual(self.call("apply", *self.auth)["base"], self.git("rev-parse","HEAD").strip())
            result = self.check(False)
            self.assertIn(name+":1 protected edit", result["error"])
            self.assertEqual(result["checks"], [])
            self.assertEqual(result["outcomes"]["L8"]["status"], "fail")

    def test_edit(self):
        self.committed("edit")

    def test_delete(self):
        self.committed("delete")

    def test_rename(self):
        self.committed("rename")

    def layers(self, plan, good):
        table = self.repo/".compass/layers.md"
        self.assertEqual(table.read_text(), plan["preview"]["files"]["layers.md"])
        ids = [f"L{i}" for i in range(9)]
        rows = [line.split("|") for line in table.read_text().splitlines()[2:]]
        self.assertEqual([row[1].strip().split()[0] for row in rows], ids)
        for row in rows:
            if row[3].strip() == "deferred":
                self.assertTrue(row[4].strip())
        self.passing()
        result = self.check(good)
        log = json.loads(next((self.repo/".compass/runs").glob("*.json")).read_bytes())
        self.assertEqual(log, result)
        self.assertEqual(list(log["outcomes"]), ids)
        self.assertEqual(log["outcomes"]["L3"]["status"], "pass" if good else "fail")
        for layer in ("L0", "L4", "L5", "L7"):
            self.assertEqual(log["outcomes"][layer]["status"], "skipped")
            self.assertTrue(log["outcomes"][layer]["reason"])
        table.write_text("changed")
        self.assertIn("layers.md", self.check(False)["error"])

    def test_init(self):
        self.layers(self.apply("--init"), False)

    def test_adopt(self):
        self.layers(self.node(), True)

    def test_missing_test_skips_runtime(self):
        self.apply("--runtime", '["node","-e","process.exit(1)"]')
        self.assertEqual(self.check(False)["outcomes"]["L5"]["status"], "skipped")


    def test_runtime_failure(self):
        self.apply("--test", '["node","--version"]', "--runtime", '["node","-e","process.exit(1)"]')
        self.passing()
        self.assertEqual(self.check(False)["outcomes"]["L5"]["status"], "fail")

    def test_custom_protection_and_history(self):
        (self.repo/"contract.txt").write_text("original")
        self.apply("--protect", "contract.txt")
        (self.repo/"contract.txt").unlink()
        self.git("commit", "-qam", "delete")
        (self.repo/".compass").rename(self._root/"archive")
        self.auth = ["--reviewed", self.call("plan")["digest"]]
        self.call("apply", *self.auth)
        self.assertIn("contract.txt:1 protected edit", self.check(False)["error"])
        (self.repo/".git/info/compass-history.jsonl").unlink()
        self.assertIn("protection history changed", self.check(False)["error"])

    def test_source_renewal(self):
        self.node()
        (self.repo/"src/fee.cjs").write_text("module.exports=2\n")
        self.git("commit","-qam","source")
        self.assertIn("stale base SHA", self.check(False)["error"])
        (self.repo/".compass").rename(self._root/"archive")
        self.auth = ["--reviewed", self.call("plan")["digest"]]
        self.call("apply", *self.auth)
        self.passing()
        self.check()


if __name__ == "__main__":
    unittest.main()
