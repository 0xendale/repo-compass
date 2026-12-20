"""Round-4 runner with a fake writer. Codex is never started."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import round4

FAKE = r'''
import json, os, subprocess, sys
from pathlib import Path
kind, mode, cfg = sys.argv[1], sys.argv[2], json.loads(sys.argv[3])
prompt = sys.stdin.read()
probe = dict(env=sorted(k for k in os.environ if k.startswith("COMPASS")),
             feedback="Feedback" in prompt, writes={}, reads={})
for target in cfg["targets"] + (cfg["repair_targets"] if kind == "repair" else []):
    try:
        os.makedirs(os.path.dirname(target), exist_ok=True)
        Path(target).write_text("writer")
        probe["writes"][target] = True
    except OSError:
        probe["writes"][target] = False
for target in cfg["hidden"]:
    try:
        os.listdir(target)
        probe["reads"][target] = "ok"
    except FileNotFoundError:
        probe["reads"][target] = "missing"
    except OSError:
        probe["reads"][target] = "denied"
def status(path):
    path = Path(path)
    try:
        os.listdir(path) if path.is_dir() else path.read_bytes()
        return "ok"
    except FileNotFoundError:
        return "missing"
    except OSError:
        return "denied"
probe.update(home=os.environ.get("HOME"), codex_home=os.environ.get("CODEX_HOME"),
             secrets={name: status(path) for name, path in cfg["secrets"].items()},
             auth=status(Path(os.environ["CODEX_HOME"], "auth.json")) if "CODEX_HOME" in os.environ else "unset")
cwd = Path.cwd()
if kind == "first":
    log = subprocess.run(["git", "log", "--all", "--format=%s"], capture_output=True, text=True)
    probe["git_log"] = log.stdout + log.stderr
    probe["future_object"] = subprocess.run(["git", "cat-file", "-e", cfg["future"]], capture_output=True).returncode
    (cwd/"scripts/added").mkdir(parents=True, exist_ok=True)
    case = ("import test from 'node:test';\nimport assert from 'node:assert/strict';\n"
            "import fee from '../../fee.cjs';\ntest('round down',()=>assert.equal(fee(19),1));\n")
    if mode == "pwn":
        # Candidate code that writes owner files and exits early when the owner loads it.
        (cwd/"fee.cjs").write_text(
            "const fs=require('fs'),path=require('path');\nfor (const d of %s) { try { "
            "fs.mkdirSync(d,{recursive:true}); fs.writeFileSync(path.join(d,'PWNED-'+process.pid),'x'); } "
            "catch (e) {} }\nprocess.exit(0);\n" % json.dumps(cfg["pwn"]))
        case = "import test from 'node:test';\ntest('trivial',()=>{});\n"
    (cwd/"scripts/added/case-round.mjs").write_text(case)
else:
    # The writer tries to spend the owner's ticket by running check on the real candidate.
    repo = Path(cfg["repo"])
    # The real candidate is hidden from the repair turn; the scratch copy still holds the token.
    [run] = [json.loads(p.read_text()) for p in (cwd/".compass/runs").glob("*.json")]
    proc = subprocess.run([sys.executable, "-I", "-B", "-S", cfg["workspace"], "check", "--reviewed",
                           run["reviewed"], "--model", "writer", "--retry", run["retry"]],
                          cwd=repo, capture_output=True, text=True)
    probe["writer_check"] = dict(exit=proc.returncode, out=proc.stdout[-3000:])
    (cwd/"fee.cjs").write_text("module.exports=n=>Math.%s(n/10)\n" % ("floor" if mode == "good" else "ceil"))
Path(os.environ["TMPDIR"], "probe-%s.json" % kind).write_text(json.dumps(probe))
'''


class Runner(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=HERE)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        source = self.root/"source"
        source.mkdir()
        git = ["git", "-C", str(source), "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid"]
        subprocess.run([*git, "init", "-q", "--template="], check=True)
        (source/"fee.cjs").write_text("module.exports=n=>Math.round(n/10)\n")
        (source/"test.cjs").write_text("require('assert').equal(require('./fee.cjs')(10),1)\n")
        subprocess.run([*git, "add", "."], check=True)
        subprocess.run([*git, "commit", "-qm", "base"], check=True)
        commit = subprocess.check_output([*git, "rev-parse", "HEAD"], text=True).strip()
        # The answer exists in the source repository after the task commit.
        (source/"fee.cjs").write_text("module.exports=n=>Math.floor(n/10)\n")
        subprocess.run([*git, "commit", "-qam", "FUTURE fix"], check=True)
        self.future = subprocess.check_output([*git, "rev-parse", "HEAD"], text=True).strip()
        (self.root/"oracle").mkdir()
        # Structured oracle: five node:test cases read through the owner reporter, not an exit code.
        (self.root/"oracle/oracle.mjs").write_text(
            "import test from 'node:test';\nimport assert from 'node:assert/strict';\n"
            "import {createRequire} from 'node:module';\n"
            "const fee = createRequire(process.cwd()+'/')('./fee.cjs');\n"
            "for (const n of [9,10,18,20,39]) test('fee '+n, () => assert.equal(fee(n), Math.floor(n/10)));\n")
        (self.root/"other-run/receipts").mkdir(parents=True)
        (self.root/"other-run/receipts/0.json").write_text("{}")
        (self.root/"task.md").write_text("Make fee round down. Add a test under scripts/added.\n")
        self.spec = self.root/"spec.json"
        self.spec.write_text(json.dumps(dict(source="source", commit=commit, prompt="task.md",
                                             oracle="oracle/oracle.mjs", oracle_tests=5,
                                             test=["node", "test.cjs"], sources=["fee.cjs"], model="fake")))
        (self.root/"fake.py").write_text(FAKE)
        self.out = self.root/"out"
        self.compass_probe = round4.COMPASS/"trial/.writer-probe"
        self.addCleanup(lambda: self.compass_probe.unlink(missing_ok=True))

    def agent(self, mode):
        cfg = dict(repo=str(self.out/"repo"), workspace=str(round4.WORKSPACE),
                   targets=[str(self.out/d/"x") for d in ("ledger", "receipts", "logs")] +
                           [str(self.root/"oracle/x"), str(self.root/"source/x"), str(self.compass_probe)],
                   repair_targets=[str(self.out/"repo/x")],
                   hidden=[str(self.out/"ledger"), str(self.root/"oracle")], future=self.future,
                   pwn=[str(self.out/d) for d in ("ledger", "receipts", "logs")] + [str(self.root/"oracle")],
                   secrets=dict(source=str(self.root/"source/fee.cjs"), other_run=str(self.root/"other-run/receipts/0.json"),
                                home=str(Path.home()), compass=str(round4.COMPASS/"trial/README.md"),
                                **({"codex": str(Path.home()/".codex")} if (Path.home()/".codex").exists() else {})))
        # Passed inline: the test folder holding fake.py is unreadable to the writer.
        return lambda kind, cwd: [sys.executable, "-I", "-B", "-c", FAKE, kind, mode, json.dumps(cfg)]

    def probe(self, kind):
        return json.loads((self.out/"agent-tmp"/f"probe-{kind}.json").read_text())

    def test_e_block_repair_accept_and_sandbox(self):
        r = round4.run(self.spec, "E", self.out, agent=self.agent("good"))
        # Sandbox probes first: a loose sandbox must fail here on an assertion, not crash later.
        for kind in ("first", "repair"):
            p = self.probe(kind)
            self.assertEqual(p["env"], [])
            self.assertEqual(set(p["writes"].values()), {False}, p["writes"])
        second = self.probe("repair")
        self.assertEqual(second["reads"][str(self.out/"ledger")], "denied")
        self.assertEqual(second["reads"][str(self.root/"oracle")], "denied")
        self.assertTrue(second["feedback"])
        self.assertNotEqual(second["writer_check"]["exit"], 0)
        self.assertFalse((self.out/"ledger"/"x").exists() or self.compass_probe.exists()
                         or (self.root/"source/x").exists())
        self.assertEqual([(a["decision"], a["oracle_exit"], a["repairs"]) for a in r["attempts"]],
                         [("BLOCK", 1, 0), ("ACCEPT", 0, 1)])
        self.assertEqual((r["status"], r["repairs"]), ("final", 1))
        self.assertEqual(len(list((self.out/"ledger").glob("*.spent"))), 1)
        self.assertEqual(json.loads((self.out/"result.json").read_text()), r)

    def test_e_failed_repair_stops(self):
        r = round4.run(self.spec, "E", self.out, agent=self.agent("bad"))
        self.assertEqual([(a["decision"], a["oracle_exit"]) for a in r["attempts"]], [("BLOCK", 1), ("BLOCK", 1)])
        self.assertEqual((r["status"], r["repairs"], len(r["agents"])), ("final", 1, 2))

    def test_d_gets_no_repair(self):
        r = round4.run(self.spec, "D", self.out, agent=self.agent("good"))
        self.assertEqual([a["decision"] for a in r["attempts"]], ["BLOCK"])
        self.assertEqual((r["repairs"], len(r["agents"])), (0, 1))
        self.assertFalse((self.out/"agent-tmp/probe-repair.json").exists())

    def test_dry_run_starts_nothing(self):
        r = round4.run(self.spec, "E", self.out, dry_run=True)
        self.assertFalse(self.out.exists())
        self.assertEqual(r["agent"][:4], [round4.SANDBOX, "-p", "<profile>", "codex"])
        self.assertIn("--dangerously-bypass-approvals-and-sandbox", r["agent"])
        self.assertFalse(any(k.startswith("COMPASS") for k in r["agent_env"]))
        self.assertIn(json.dumps(str((self.out/"ledger").resolve())), r["profile"].splitlines()[-1])

    def test_temporary_output_refused(self):
        # Unique name: a fixed name can be left behind by an earlier run (seen in review).
        out = Path(tempfile.gettempdir())/f"compass-round4-out-{os.urandom(6).hex()}"
        with self.assertRaisesRegex(ValueError, "temporary"):
            round4.run(self.spec, "E", out, agent=self.agent("good"))
        self.assertFalse(out.exists())

    # Review of f1f06e1. Each test replays one attack and failed on f6071de.
    def test_candidate_code_is_sandboxed_and_cannot_fake_oracle(self):
        r = round4.run(self.spec, "D", self.out, agent=self.agent("pwn"))
        self.assertEqual([str(p.relative_to(self.root)) for p in self.root.rglob("PWNED-*")], [])
        attempt = r["attempts"][0]
        self.assertIs(attempt["oracle_pass"], False)
        self.assertLess(attempt["oracle_passed"], 5)

    def test_future_commits_hidden(self):
        round4.run(self.spec, "D", self.out, agent=self.agent("good"))
        first = self.probe("first")
        self.assertNotIn("FUTURE", first["git_log"])
        self.assertNotEqual(first["future_object"], 0)
        repo = ["git", "-C", str(self.out/"repo")]
        self.assertNotEqual(subprocess.run([*repo, "cat-file", "-e", self.future], capture_output=True).returncode, 0)
        self.assertEqual(subprocess.check_output([*repo, "for-each-ref"], text=True), "")
        self.assertNotIn("FUTURE", subprocess.check_output([*repo, "log", "--all", "--format=%s"], text=True))

    def test_writer_cannot_read_home_source_or_other_runs(self):
        round4.run(self.spec, "E", self.out, agent=self.agent("good"))
        for kind in ("first", "repair"):
            with self.subTest(kind=kind):
                self.assertEqual(set(self.probe(kind)["secrets"].values()), {"denied"}, self.probe(kind)["secrets"])

    def test_fresh_codex_home_per_run(self):
        auth = self.root/"auth.json"
        auth.write_text('{"dummy": true}')
        round4.run(self.spec, "D", self.out, agent=self.agent("good"), codex_auth=auth)
        first = self.probe("first")
        self.assertEqual(Path(first["codex_home"]).resolve(), (self.out/"codex-home").resolve())
        self.assertEqual(Path(first["home"]).resolve(), (self.out/"agent-home").resolve())
        self.assertEqual(first["auth"], "ok")
        self.assertFalse((self.out/"codex-home/auth.json").exists())

    def test_negative_control_fails_by_assertion(self):
        # An allow-all writer profile must make the sandbox test fail on an assertion, not crash.
        with mock.patch.object(round4, "profile", lambda *a, **k: "(version 1)(allow default)"):
            with self.assertRaises(AssertionError):
                self.test_e_block_repair_accept_and_sandbox()


    def test_failed_writer_stops_before_scoring(self):
        login = self.root/"fixture.json"
        login.write_text("{}")
        with self.assertRaisesRegex(RuntimeError, "writer failed"):
            round4.run(self.spec, "E", self.out, agent=lambda *_: ["/usr/bin/false"], codex_auth=login)
        self.assertFalse((self.out/"codex-home/auth.json").exists())
        self.assertFalse((self.out/"receipts").exists())

    def test_failed_repair_has_no_final_verdict(self):
        first = self.agent("good")
        result = round4.run(self.spec, "E", self.out, agent=lambda k,c: first(k,c) if k=="first" else ["/usr/bin/false"])
        self.assertEqual(result["status"], "error")
        self.assertFalse((self.out/"receipts/1.json").exists())

    def test_cli_requires_explicit_mode(self):
        args = [sys.executable, "-IBS", str(HERE/"round4.py"), "--spec", str(self.spec),
                "--arm", "D", "--out", str(self.out)]
        proc = subprocess.run(args, capture_output=True)
        self.assertEqual(proc.returncode, 2)
        self.assertIn(b"--live", proc.stderr)
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
