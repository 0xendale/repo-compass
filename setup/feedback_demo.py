"""Offline fee fixture. All edits occur inside a new temporary repository."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"trial"))
from attempt import score, GIT, SAFE


def demo(folder, good=True, target="fee.cjs", arm="E", provider=None):
    repo = folder/"repo"
    repo.mkdir()
    # The owner pins the ledger at plan time; keep it in the disposable folder.
    env = {**SAFE, "COMPASS_LEDGER": str(folder/"ledger")}
    def run(*cmd):
        return subprocess.check_output(cmd,cwd=repo,env=env,stderr=subprocess.PIPE)
    run(*GIT,"init","-q","--template=")
    (repo/"fee.cjs").write_text("module.exports=n=>Math.round(n/10)\n")
    (repo/"test.cjs").write_text("require('assert').equal(require('./fee.cjs')(10),1)\n")
    run(*GIT,"add",".")
    run(*GIT,"-c","user.name=Fixture","-c","user.email=fixture@example.invalid","commit","-qm","base")
    # Structured oracle: five node:test cases, counted through the owner reporter.
    oracle = folder/"oracle"/"oracle.mjs"
    oracle.parent.mkdir()
    oracle.write_text("import test from 'node:test';\nimport assert from 'node:assert/strict';\n"
                      "import {createRequire} from 'node:module';\n"
                      "const fee = createRequire(process.cwd()+'/')('./fee.cjs');\n"
                      "for (const n of [9,10,18,20,39]) test('fee '+n, () => assert.equal(fee(n), Math.floor(n/10)));\n")
    script = [sys.executable,"-IBS",str(HERE/"workspace.py")]
    opts = ["--test",'["node","test.cjs"]',"--arm",arm]
    digest = json.loads(run(*script,"plan",*opts))["digest"]
    run(*script,"apply",*opts,"--reviewed",digest)
    case = repo/"scripts/added/case-round.mjs"
    case.parent.mkdir(parents=True)
    case.write_text("import test from 'node:test';\nimport assert from 'node:assert/strict';\n"
                    "import fee from '../../fee.cjs';\ntest('round down',()=>assert.equal(fee(19),1));\n")
    def repair(feedback):
        assert feedback["layer"]=="L3" and feedback["location"].endswith("case-round.mjs:4")
        method = "floor" if good else "ceil"
        return {target:f"module.exports=n=>Math.{method}(n/10)\n".encode()}

    return score(repo,digest,"scripted",folder/"receipts",oracle,["fee.cjs"],
                 (lambda f: provider(folder,f)) if provider else repair, oracle_tests=5)


if __name__=="__main__":
    for good in (True,False):
        with tempfile.TemporaryDirectory(dir=HERE) as folder:
            results = demo(Path(folder),good)
            for r in results:
                print(json.dumps({k:r[k] for k in ("time_ns","previous","repairs","decision",
                      "oracle_exit","oracle_pass","oracle_passed","feedback","diff_sha256") if k in r}))
            assert [r["decision"] for r in results]==["BLOCK","ACCEPT" if good else "BLOCK"]
