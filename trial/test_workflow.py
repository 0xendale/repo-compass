import itertools
import json
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run as r
import review


class Workflow(unittest.TestCase):
    def test_entry_points(self):
        for mode in ("init", "adopt"):
            args = [] if mode == "init" else [str(r.f.SHOP/"shop"), "transport.py", "app.py", "storage.py"]
            raw = (r.SKILL/"assets"/(mode+".json")).read_bytes()
            p = subprocess.run(r.f.PYTHON + [str(r.SKILL/"scripts/review.py"), *args],
                               input=raw, capture_output=True, check=True)
            preview = json.loads(p.stdout)
            self.assertEqual(preview, r.setup(mode)[0])
            self.assertEqual(preview["baseline"], "not run")
            self.assertEqual(len(preview["preview_only"]), 3 if mode == "init" else 0)

    def test_existing_ci_is_not_a_run(self):
        root = r.HERE.parent / "fixtures/slug"
        names = ["main.py", "slug.py", "test_slug.py", ".github/workflows/test.yml"]
        files = review.read_selected(root, names)
        self.assertIn("python3 -m unittest discover", files[names[3]].splitlines()[7])
        spec = dict(r.setup("adopt")[0]["plan"], files=names, owner="titles",
                    intent="Handle literal spaces", rule="Delegate to slugify",
                    counterexample="Whitespace preserved", acceptance="Red Fox becomes red-fox",
                    unknown=["Tabs"], checks=["space"],
                    hooks={"CI": "workflow:8", "lint": "unknown", "tests": "test_slug.py:6"},
                    observations=[[names[3], 8, 8, "Declared command"], [names[2], 6, 6, "Space assertion"]])
        packet = review.preview(spec, files)
        self.assertEqual(packet["baseline"], "not run")
        self.assertEqual(packet["bytes"], 466)

    def test_scope_and_citations(self):
        root = r.f.SHOP/"shop"
        for name in ("../check.py", "/tmp/file", ".git/config", "a/b/c/d/e/f"):
            with self.assertRaises(ValueError):
                review.read_selected(root, [name])
        spec = r.setup("adopt")[0]["plan"]
        spec["observations"][0][2] = 500
        with self.assertRaises(ValueError):
            review.preview(spec, r.f.FILES)

    def test_gate_witnesses_and_repair(self):
        expected = {"adopt": {"T01": "projected", "public-output": "extra",
                              "existing-show": "regression"},
                    "init": {"pricing-boundary": "inline", "rounding-examples": "nearest",
                             "positive-domain": "drift"}}
        for mode, witnesses in expected.items():
            run = r.exercise(mode)
            rows = {a["id"]: a for a in run["attempts"]}
            for gate, case in witnesses.items():
                self.assertNotEqual(rows[case]["receipt"]["results"][gate], "pass")
                self.assertTrue(rows[case]["decision"].startswith("BLOCK"))
            self.assertEqual(run["handoff"]["decision"], "ACCEPT")
            self.assertFalse(run["handoff"]["applied"])
            if mode == "adopt":
                self.assertEqual(rows["overfit"]["decision"], "BLOCK independent acceptance")

    def test_stale_weakened_and_protected(self):
        for mode, name in [("adopt","allowed"), ("init","good")]:
            _, base, approval = r.setup(mode)
            patch = r.candidate(mode, name)
            proof = r.receipt(base, patch, dict.fromkeys(base["checks"], "pass"),
                              {"boundary": True, "behavior": True, "regression": False})
            def blocked(current=base, change=patch, grant=approval, evidence=proof):
                self.assertTrue(r.decide(base, current, change, grant, evidence).startswith("BLOCK"))
            blocked(change={base["editable"]: "changed"})
            blocked(current=dict(base, snapshot="new"))
            blocked(current=dict(base, checks=base["checks"][:-1]))
            blocked(current=dict(base, oracle="weaker"))
            blocked(current=dict(base, verifier="replaced"))
            blocked(grant=None)
            blocked(grant=dict(approval, reviewer=base["author"]))
            blocked(evidence=dict(proof, results={}))
            blocked(evidence=dict(proof, oracle="different"))
            blocked(evidence=dict(proof, policy="different"))
            for path in ("test_preview.py","policy.json","oracle.py",".github/workflows/check.yml"):
                blocked(change={**patch, path: "weaken"})

    def test_finite_acceptance_invariant(self):
        # Exhaust all 2^9 combinations in this abstraction, including one bit per gate.
        _, base, approval = r.setup("adopt")
        patch = r.candidate("adopt","allowed")
        accepted = 0
        for bits in itertools.product((False, True), repeat=9):
            fresh, scope, grant, bound, oracle, independent, *gates = bits
            results = {k: "pass" if ok else "fail" for k, ok in zip(base["checks"],gates)}
            proof = {"policy": r.digest(base), "binding": r.digest([base,patch]) if bound else "",
                     "oracle": base["oracle"] if oracle else "", "results": results,
                     "independent": independent}
            outcome = r.decide(base, base if fresh else {}, patch if scope else {},
                               approval if grant else None, proof)
            self.assertEqual(outcome == "ACCEPT", all(bits))
            accepted += outcome == "ACCEPT"
        self.assertEqual(accepted, 1)

    def test_dry_arm_separation(self):
        result = r.arms()
        self.assertFalse(result["eligible_for_real_results"])
        rows = result["rows"]
        self.assertEqual("".join(x["arm"] for x in rows), "ABCDE")
        self.assertEqual(len({tuple(a["binding"] for a in x["attempts"]) for x in rows}), 1)
        for row in rows:
            arm = row["arm"]
            self.assertEqual(bool(row["prompt"]), arm in "BDE")
            self.assertEqual(row["attempts"][0]["gate"], "off" if arm in "AB" else "reject")
            self.assertEqual(bool(row["attempts"][0]["feedback"]), arm == "E")
            self.assertEqual([a["correct"] for a in row["attempts"]], [False,False,True])
            self.assertIsNone(row["metrics"]["tokens"])
            self.assertEqual(row["metrics"]["mutant_survivors"], ["overfit"] if arm in "CDE" else None)


if __name__ == "__main__":
    unittest.main()
