"""Exercise classification through the public plan, apply and check commands."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_workspace


class Static(unittest.TestCase):
    setUp = test_workspace.Workspace.setUp
    git = test_workspace.Workspace.git
    call = test_workspace.Workspace.call
    apply = test_workspace.Workspace.apply
    check = test_workspace.Workspace.check
    passing = test_workspace.Workspace.passing

    def node(self, lint=False):
        scripts = {"test": "node test.cjs"}
        if lint:
            scripts["lint"] = "node lint.cjs"
            (self.repo/"lint.cjs").write_text(
                "if (/console[.]log/.test(require('fs').readFileSync('fee.cjs','utf8'))) process.exit(1);\n")
        (self.repo/"package.json").write_text(json.dumps({"scripts": scripts}))
        (self.repo/"fee.cjs").write_text("module.exports = 1;\n")
        (self.repo/"test.cjs").write_text("require('assert').equal(require('./fee.cjs'),1);\n")
        table = self.apply()["preview"]["files"]["layers.md"]
        self.passing()
        return next(line for line in table.splitlines() if line.startswith("| L2 "))

    def test_no_lint(self):
        reason = "không tìm thấy lint/typecheck; chỉ chạy git diff --check (khoảng trắng)"
        self.assertIn("| deferred | "+reason, self.node())
        result = self.check()
        self.assertEqual(result["outcomes"]["L2"], {"status":"deferred", "reason":reason})
        self.assertEqual(result["checks"][0]["layer"], "auxiliary")
        self.assertEqual(result["checks"][0]["exit"], 0)
        (self.repo/"fee.cjs").write_text("module.exports = 1;  \n")
        blocked = self.check(False)
        self.assertEqual(blocked["failure"]["check"], "auxiliary")
        self.assertEqual(blocked["outcomes"]["L2"], result["outcomes"]["L2"])

    def test_lint(self):
        self.assertIn("| npm run lint | cần owner |", self.node(True))
        run = self.check()
        self.assertEqual(run["outcomes"]["L2"]["status"], "pass")
        self.assertEqual([c["argv"] for c in run["checks"] if c["layer"]=="L2"],
                         [["npm","run","lint"]])
        (self.repo/"fee.cjs").write_text("console.log(1); module.exports = 1;\n")
        self.assertEqual(self.check(False)["outcomes"]["L2"]["status"], "fail")

    def test_manifest_proposals(self):
        for name in ("tsconfig.json","eslint.config.js","Cargo.toml","go.mod"):
            (self.repo/name).write_text("")
        (self.repo/"pyproject.toml").write_text("[tool.ruff.lint]\n[tool.mypy]\n")
        checks = self.apply()["preview"]["checks"]
        self.assertEqual({tuple(argv[:2]) for layer,argv in checks if layer=="L2"},
                         {("tsc","--noEmit"), ("eslint","."), ("cargo","clippy"),
                          ("go","vet"), ("ruff","check"), ("mypy",".")})


if __name__ == "__main__":
    unittest.main()
