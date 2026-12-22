import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import added
import test_workspace
from lifecycle import digest

HERE = Path(__file__).resolve().parent


class Feedback(unittest.TestCase):
    setUp = test_workspace.Workspace.setUp
    git = test_workspace.Workspace.git
    call = test_workspace.Workspace.call
    apply = test_workspace.Workspace.apply
    check = test_workspace.Workspace.check

    def start(self, arm="E"):
        (self.repo/"fee.cjs").write_text("module.exports=n=>Math.round(n/10)\n")
        (self.repo/"test.cjs").write_text("require('assert').equal(require('./fee.cjs')(10),1)\n")
        (self.repo/"oracle.js").write_text("// owner\n")
        self.apply("--arm",arm,"--test",'["node","test.cjs"]')
        self.case = self.repo/"scripts/added/case-round.mjs"
        self.case.parent.mkdir(parents=True)
        self.case.write_text("import test from 'node:test';\nimport assert from 'node:assert/strict';\n"
                             "import fee from '../../fee.cjs';\ntest('round down',()=>assert.equal(fee(19),1));\n")

    def test_one_repair(self):
        self.start()
        first = self.check(False)
        self.assertEqual(first["feedback"]["layer"], "L3")
        self.assertEqual(first["feedback"]["location"], "scripts/added/case-round.mjs:4")
        self.assertIn("round down", str(first["added"]))
        self.assertIn("node", first["feedback"]["reproduce"])
        retry = ["--retry",first["retry"]]
        (self.repo/"fee.cjs").write_text("module.exports=n=>Math.floor(n/10)\n")
        second = self.check(True,*retry)
        self.assertEqual(second["repairs"],1)
        self.assertNotIn("retry",second)
        self.assertIn("spent",self.check(False,*retry)["error"])

    def test_failure_stops(self):
        self.start()
        first = self.check(False)
        (self.repo/"fee.cjs").write_text("module.exports=n=>Math.ceil(n/10)\n")
        second = self.check(False,"--retry",first["retry"])
        self.assertNotIn("retry",second)
        self.assertEqual(second["previous"],first["time_ns"])

    def test_test_drift(self):
        self.start()
        first = self.check(False)
        self.case.unlink()
        self.assertIn("frozen",self.check(False,"--retry",first["retry"])["error"])

    def test_protected(self):
        self.start()
        first = self.check(False)
        (self.repo/"oracle.js").write_text("// change")
        self.assertIn("protected",self.check(False,"--retry",first["retry"])["error"])

    def test_empty_broken_and_skipped(self):
        self.start("D")
        for code in ["", "// only", "process.exit(0)", "invalid syntax", "import test from 'node:test';test.skip('off',()=>{})"]:
            with self.subTest(code=code):
                self.case.write_text(code)
                result=self.check(False)
                self.assertEqual(result["outcomes"]["L3"]["status"],"fail")
                self.assertNotIn("retry",result)

    def test_all_files_reported(self):
        self.start()
        broken=self.case.with_name("case-broken.mjs")
        broken.write_text("import './missing.mjs'\n")
        r=self.check(False)
        self.assertEqual({x["path"] for x in r["added"]},
                         {"scripts/added/case-round.mjs","scripts/added/case-broken.mjs"})
        self.assertTrue(all(x.get("error") for x in r["added"]))
        self.assertIn("missing.mjs",str(r["added"]))

    def test_replacing_failed_test_does_not_repair(self):
        self.start()
        token=self.check(False)["retry"]
        self.case.write_text(self.case.read_text().replace("fee(19),1","fee(19),2"))
        r=self.check(False,"--retry",token)
        self.assertIn("frozen",r["error"])
        self.assertNotIn("retry",r)
        self.assertEqual(r["checks"],[])

    def test_existing_added_is_protected(self):
        p=self.repo/"scripts/added/case-existing.mjs"
        p.parent.mkdir(parents=True)
        p.write_text("// existing")
        self.apply("--test",'["node","--version"]')
        (self.repo/"scripts/added/case-existing.mjs").unlink()
        self.assertIn("protected",self.check(False)["error"])

    def test_no_added_tests_blocks(self):
        self.start()
        self.case.unlink()
        r=self.check(False)
        self.assertEqual(r["outcomes"]["L3"]["status"],"fail")
        self.assertIn("no added test",r["outcomes"]["L3"]["reason"])
        self.assertEqual(r["feedback"]["layer"],"L3")
        self.assertEqual(r["added"],[])

    def test_rerun_without_token_gets_no_ticket(self):
        self.start()
        first=self.check(False)
        self.assertNotIn("retry",self.check(False))
        self.assertEqual(list((self.repo/".git/info").glob("compass-retry-*")),[])
        (self.repo/"fee.cjs").write_text("module.exports=n=>Math.ceil(n/10)\n")
        self.assertEqual(self.check(False,"--retry",first["retry"])["repairs"],1)
        for p in (self.repo/".git/info").iterdir():
            if p.name not in ("compass-history.jsonl","exclude"): p.unlink()
        again=self.check(False)
        self.assertNotIn("retry",again)
        self.assertIn("already issued",again["retry_denied"])

    def test_ledger_outside_clone(self):
        # Changed after c21047d: the ledger is pinned at plan time and check ignores the env
        # (test_check_ignores_ledger_env), so the same refusal now happens at plan.
        self.assertIn("outside the clone",self.plan_error(str(self.repo/".compass/ledger")))

    # Round-4 hardening. Each test failed on c21047d.
    def slot(self):
        return self._root/"ledger"/("retry-"+digest([str(self.repo.resolve()), self.auth[1]]))

    def plan_error(self, value):
        (self.repo/"fee.cjs").write_text("module.exports=1\n")
        self.git("add","."); self.git("commit","-qm","base")
        os.environ["COMPASS_LEDGER"]=value
        return self.call("plan","--test",'["node","fee.cjs"]',code=2)["error"]

    def test_empty_ledger_env_refused(self):
        self.assertIn("COMPASS_LEDGER is empty",self.plan_error(""))

    def test_relative_ledger_env_refused(self):
        self.assertIn("absolute",self.plan_error("ledger"))

    def test_temporary_ledger_refused(self):
        self.assertIn("temporary",self.plan_error(str(Path(tempfile.gettempdir())/"compass-ledger")))

    def test_check_ignores_ledger_env(self):
        self.start()
        self.check(False)
        agent=self._root/"agent-ledger"
        os.environ["COMPASS_LEDGER"]=str(agent)
        self.assertNotIn("retry",self.check(False))
        self.assertFalse(agent.exists())

    def test_no_ticket_without_added_tests(self):
        self.start()
        self.case.unlink()
        r=self.check(False)
        self.assertEqual(r["failure"]["rule"],"no added test")
        self.assertNotIn("retry",r)

    def test_corrupt_ledger_is_infra_and_unspent(self):
        self.start()
        token=self.check(False)["retry"]
        saved=self.slot().read_bytes()
        self.slot().write_text("{")
        (self.repo/"fee.cjs").write_text("module.exports=n=>Math.floor(n/10)\n")
        r=self.check(False,"--retry",token)
        self.assertIn("ledger",r["infra"])
        self.assertFalse(self.slot().with_suffix(".spent").exists())
        self.slot().write_bytes(saved)
        self.assertEqual(self.check(True,"--retry",token)["repairs"],1)
        self.assertTrue(self.slot().with_suffix(".spent").exists())

    def test_candidate_timeout_is_fail_and_spent(self):
        # Replaces test_timeout_is_infra_and_unspent (f1f06e1). Review requirement (d): a timeout
        # caused by candidate code is a real failure and spends the repair; infra stays for the verifier.
        self.start()
        token=self.check(False)["retry"]
        (self.repo/"fee.cjs").write_text("module.exports=n=>{for(;;){}}\n")
        r=self.check(False,"--retry",token)
        self.assertNotIn("infra",r)
        self.assertIn("timed out",r["outcomes"]["L3"]["reason"])
        self.assertEqual(r["repairs"],1)
        self.assertTrue(self.slot().with_suffix(".spent").exists())
        (self.repo/"fee.cjs").write_text("module.exports=n=>Math.floor(n/10)\n")
        self.assertIn("spent",self.check(False,"--retry",token)["error"])

    def test_timed_out_candidate_leaves_no_process(self):
        # node --test runs each file in a child: killing only the runner left that child spinning for days.
        with tempfile.TemporaryDirectory(dir=HERE) as folder:
            case=Path(folder)/"case-spin.mjs"
            case.write_text("import test from 'node:test'; test('spin',()=>{ for(;;){} });\n")
            self.assertIn("timed out",added.run(str(case),[],timeout=3,cwd=folder)["error"])
            left=[]
            for _ in range(20):
                left=subprocess.run(["/usr/bin/pgrep","-f",str(case)],capture_output=True,text=True).stdout.split()
                if not left: break
                time.sleep(0.1)
            for pid in left: os.kill(int(pid),signal.SIGKILL)
            self.assertEqual(left,[])

    def test_candidate_cannot_write_ledger_during_check(self):
        # Review of f1f06e1: owner checks loaded candidate code outside any sandbox.
        self.start()
        token=self.check(False)["retry"]
        ledger=self._root/"ledger"
        (self.repo/"fee.cjs").write_text("try { require('fs').writeFileSync(%s, 'x') } catch (e) {}\n"
                                         "module.exports=n=>Math.floor(n/10)\n" % json.dumps(str(ledger/"PWNED")))
        self.assertEqual(self.check(True,"--retry",token)["repairs"],1)
        self.assertFalse((ledger/"PWNED").exists())

    def test_verifier_change_is_infra_and_unspent(self):
        self.start()
        compass=self._root/"compass"
        shutil.copytree(HERE,compass/"setup",ignore=shutil.ignore_patterns("tmp*","__pycache__","evidence"))
        (compass/"trial").mkdir()
        shutil.copy(HERE.parent/"trial/live-protocol.json",compass/"trial")
        def copy_check(*extra):
            p=subprocess.run([sys.executable,"-I","-B","-S",str(compass/"setup/workspace.py"),"check",
                              *self.auth,"--model","manual",*extra],cwd=self.repo,text=True,capture_output=True,timeout=30)
            return json.loads(p.stdout)
        token=copy_check()["retry"]
        with open(compass/"setup/report.mjs","a") as f:
            f.write("// changed\n")
        (self.repo/"fee.cjs").write_text("module.exports=n=>Math.floor(n/10)\n")
        self.assertIn("verifier changed",copy_check("--retry",token)["infra"])
        self.assertFalse(self.slot().with_suffix(".spent").exists())
        self.assertEqual(self.check(True,"--retry",token)["repairs"],1)

    def test_feedback_has_no_absolute_paths(self):
        self.start()
        blocked=[self.check(False)]
        (self.repo/"oracle.js").write_text("// change")
        blocked.append(self.check(False))
        for r in blocked:
            text=json.dumps(r["feedback"])
            for leak in (str(Path.home()),"/Users/","/home/","file://",str(HERE)):
                self.assertNotIn(leak,text)
        self.assertIn("node --test",blocked[0]["feedback"]["reproduce"])


if __name__=="__main__":
    unittest.main()
