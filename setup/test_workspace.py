import json
import os
import subprocess
import shutil
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

HERE = Path(__file__).resolve().parent


class Workspace(unittest.TestCase):
    def git(self, *args):
        return subprocess.check_output(["git", "-c", "user.name=Local", "-c",
            "user.email=test@example.invalid", "-c", "core.hooksPath=/dev/null", *args],
            cwd=self.repo, text=True)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=HERE)
        self.addCleanup(tmp.cleanup)
        self._root = Path(tmp.name)
        self.repo = self._root/"source"
        self.repo.mkdir()
        # Repair tickets live outside the clone; keep them in the disposable folder.
        env = mock.patch.dict(os.environ, COMPASS_LEDGER=str(self._root/"ledger"))
        env.start()
        self.addCleanup(env.stop)
        self.git("init","-q","--template=","-b","main")

    def call(self, *args, code=0, data=""):
        run = subprocess.run([sys.executable,"-I","-B","-S",str(HERE/"workspace.py"),*args],
            cwd=self.repo,input=data,text=True,capture_output=True,timeout=15)
        self.assertEqual(run.returncode,code,run.stdout+run.stderr)
        return json.loads(run.stdout)

    def apply(self,*opts):
        self.git("add",".")
        self.git("commit","--allow-empty","-qm","base")
        original = self.repo
        if original == self._root/"source":
            self.repo = self._root/"copy"
            shutil.copytree(original,self.repo)
        before = self.git("status","--porcelain")
        p = self.call("plan",*opts)
        self.auth = ["--reviewed",p["digest"]]
        self.call("apply",*opts,*self.auth)
        self.assertEqual(self.git("status","--porcelain","-uall"),before)
        self.assertEqual(self.git("diff","HEAD"),"")
        self.assertFalse((original/".compass").exists() and original != self.repo)
        return p

    def passing(self):
        # L3 now blocks without an added test; give checks that target other layers one.
        case = self.repo/"scripts/added/case-ok.mjs"
        case.parent.mkdir(parents=True, exist_ok=True)
        case.write_text("import test from 'node:test';\ntest('ok',()=>{});\n")

    def check(self,ok=True,*args):
        r = self.call("check",*self.auth,"--model","manual",*args,code=0 if ok else 2)
        self.assertEqual(r["decision"], "ACCEPT" if ok else "BLOCK")
        return r

    def test_node(self):
        (self.repo/"package.json").write_text('{"scripts":{"test":"node test.cjs"}}')
        (self.repo/"test.cjs").write_text('require("node:assert").equal(require("./fee.cjs")(19),1)')
        fee = self.repo/"fee.cjs"
        fee.write_text("module.exports=n=>Math.floor(n/10)")
        self.apply()
        self.passing()
        fee=self.repo/"fee.cjs"
        fee.write_text("module.exports=n=>Math.round(n/10)")
        self.assertIn("test.cjs:",str(self.check(False)))
        fee.write_text("module.exports=n=>Math.trunc(n/10)")
        self.check(True,"--repairs","1")

    def test_existing_rules(self):
        agent=self.repo/"AGENTS.md"
        agent.write_text("Run npm run legacy\n")
        (self.repo/".cursor/rules").mkdir(parents=True)
        (self.repo/".cursor/rules/main.mdc").write_text("Stay local")
        (self.repo/"package.json").write_text('{"scripts":{"test":"node --version"}}')
        ci=self.repo/".github/workflows"
        ci.mkdir(parents=True)
        (ci/"ci.yml").write_text("steps:\n  - run: npm run test\n")
        plan=self.apply()
        agent=self.repo/"AGENTS.md"
        self.assertIn("legacy",plan["preview"]["files"]["proposals.md"])
        self.assertEqual(set(plan["preview"]["protected"]),{"AGENTS.md","package.json",".cursor/rules/main.mdc",".github/workflows/ci.yml"})
        self.assertIn("seen in CI: test",plan["preview"]["files"]["proposals.md"])
        self.assertEqual(agent.read_text(),"Run npm run legacy\n")
        config=self.call("hook",*self.auth)
        cmd=config["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
        for path,expected in [("AGENTS.md",2),(".cursor/rules/main.mdc",2),("src/file.js",0),
                              (".compass/protected.txt",2),("../other",2),(".github/workflows/build.yml",2)]:
            event=json.dumps({"tool_name":"Edit","tool_input":{"file_path":str(self.repo/path)}})
            proc=subprocess.run(["/bin/sh","-c",cmd],cwd=self.repo,text=True,input=event,
                                capture_output=True,timeout=5)
            self.assertEqual(proc.returncode,expected,proc.stderr)
        agent.write_text("changed")
        self.assertIn("AGENTS.md:1",self.check(False)["error"])
        self.git("add","AGENTS.md")
        agent.write_text("Run npm run legacy\n")
        self.assertIn("AGENTS.md",self.check(False)["error"])
        self.git("restore","--staged","AGENTS.md")
        (self.repo/"test.cjs").write_text("// new test")
        self.assertIn("test.cjs",self.check(False)["error"])
        (self.repo/"test.cjs").unlink()
        (self.repo/".compass/protected.txt").write_text("")
        self.assertIn("protected.txt",self.check(False)["error"])

    def test_stale(self):
        self.apply("--init")
        self.git("commit","--allow-empty","-qm","later")
        self.assertIn("stale base",self.check(False)["error"])

    def test_init(self):
        self.apply("--init")
        self.passing()
        self.check(False)
        (self.repo/"src").mkdir()
        src=self.repo/"src/greet.cjs"
        src.write_bytes((self.repo/".compass/bad.cjs").read_bytes())
        self.check(False,"--repairs","1")
        src.write_text("module.exports = name => 'Hello, ' + name + '!';\n")
        self.check(True,"--repairs","2")
        logs=[json.loads(p.read_bytes()) for p in sorted((self.repo/".compass/runs").glob("*.json"))]
        self.assertEqual([r["repairs"] for r in logs],[0,1,2])
        self.assertEqual(self.git("status","--porcelain"),"?? scripts/\n?? src/\n")

    def test_missing_command_and_review(self):
        self.git("commit","--allow-empty","-qm","base")
        self.call("apply","--reviewed","wrong",code=2)
        self.assertFalse((self.repo/".compass").exists())
        self.apply()
        self.assertIn("no reviewed check",self.check(False)["error"])

    def test_arms(self):
        parent=self.repo
        for arm in "ABCDE":
            with self.subTest(arm=arm):
                self.repo=parent/arm
                self.repo.mkdir()
                self.git("init","-q","--template=")
                src=self.repo/"hello.go"
                src.write_text("package main\n")
                self.apply("--arm",arm)
                src.write_text("package main  \n")
                result=self.call("coach",*self.auth,code=2 if arm in "CDE" else 0)
                self.assertEqual(bool(result["instruction"]),arm in "BDE")
                self.assertEqual("failure" in result,arm=="E")

    def test_diff_changes_during_review(self):
        src = self.repo/"sample.js"
        src.write_text("const x=1;")
        self.apply("--test", '["node","-e","require(\'fs\').appendFileSync(\'sample.js\',\' \')"]')
        self.passing()
        # Changed after f6071de: checks now run in the candidate sandbox, so the write is denied
        # instead of detected afterwards. The candidate must stay unchanged and the check must fail.
        r = self.check(False)
        self.assertEqual(r["outcomes"]["L3"]["status"], "fail")
        self.assertEqual((self.repo/"sample.js").read_text(), "const x=1;")

    def test_owner_command(self):
        (self.repo/"source.js").write_text("const x=1;")
        self.apply("--test",'["node","--check","source.js"]')
        self.passing()
        self.check()
        (self.repo/"source.js").write_text("const = ;")
        self.assertIn("source.js:1",str(self.check(False)))

    def test_manifest_proposals(self):
        for path in ("go.mod","Cargo.toml","pyproject.toml"):
            (self.repo/path).write_text("")
        self.git("add",".")
        self.git("commit","-qm","manifest")
        proposals=self.call("plan")["preview"]["checks"]
        self.assertEqual({argv[0] for _,argv in proposals},{"git","cargo","go","python3"})


    def counted(self, expected, source):
        (self.repo/"price.test.mjs").write_text(source)
        self.apply("--test", json.dumps(["node", "--compass-count", str(expected), "price.test.mjs"]))
        self.passing()

    def test_count_exact(self):
        self.counted(1, "import test from 'node:test';test('price',()=>{});")
        self.check()

    def test_count_short(self):
        self.counted(2, "import test from 'node:test';test('price',()=>{});")
        self.assertIn("Expected 2 passing cases", self.check(False)["diagnostic"])

    def test_count_empty_exit(self):
        self.counted(1, "process.exit(0)")
        self.assertIn("observed 0", self.check(False)["diagnostic"])

    def test_count_invalid_plan(self):
        self.git("commit", "--allow-empty", "-qm", "base")
        for opts in [[], ["0","price.test.mjs"], ["1","missing.mjs"]]:
            result = self.call("plan", "--test", json.dumps(["node","--compass-count",*opts]), code=2)
            self.assertIn("tracked test file", result["error"])


if __name__ == "__main__":
    unittest.main()
