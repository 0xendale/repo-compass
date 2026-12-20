import json
from pathlib import Path
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"setup"))
from feedback_demo import demo
from attempt import eligible, repair_token


class Attempts(unittest.TestCase):
    def test_gate_and_independent_scoring(self):
        for good in (False, True):
            with self.subTest(good=good), tempfile.TemporaryDirectory(dir=HERE) as tmp:
                folder = Path(tmp)
                results = demo(folder,good)
                self.assertEqual([r["decision"] for r in results],["BLOCK","ACCEPT" if good else "BLOCK"])
                self.assertEqual([r["oracle_exit"] for r in results],[1,0 if good else 1])
                self.assertEqual(len(list((folder/"repo/.compass/runs").glob("*.json"))),2)
                self.assertNotIn("retry",results[-1])
                for i, result in enumerate(results):
                    receipt = json.loads((folder/f"receipts/{i}.json").read_bytes())
                    self.assertEqual(result,receipt)
                    patch = (folder/f"receipts/{i}.diff").read_text()
                    self.assertIn("case-round.mjs",patch)
                    if i:
                        self.assertIn("fee.cjs",patch)
                        self.assertIn("Math.floor" if good else "Math.ceil",patch)

    def test_no_repair_in_d(self):
        with tempfile.TemporaryDirectory(dir=HERE) as tmp:
            results=demo(Path(tmp),arm="D")
            self.assertEqual(len(results),1)
            self.assertEqual(results[0]["decision"],"BLOCK")

    def test_patch_cannot_target_tests(self):
        with tempfile.TemporaryDirectory(dir=HERE) as tmp:
            with self.assertRaisesRegex(ValueError,"unapproved repair path"):
                demo(Path(tmp),target="test.cjs")
            self.assertIn("require('assert')",(Path(tmp)/"repo/test.cjs").read_text())

    # Round-4 hardening. Each test failed on c21047d.
    def test_attempt_is_the_counter(self):
        with tempfile.TemporaryDirectory(dir=HERE) as tmp:
            results=demo(Path(tmp))
            self.assertEqual([r["attempt"] for r in results],
                             [dict(index=0,repairs=0,status="repair",counted_by="attempt.py"),
                              dict(index=1,repairs=1,status="final",counted_by="attempt.py")])

    def test_repair_token_rules(self):
        block=dict(arm="E",decision="BLOCK",failure=dict(check="L3",rule="added test"),retry="t")
        self.assertEqual(repair_token(block),"t")
        for change in (dict(arm="D"),dict(infra="timed out"),dict(decision="ACCEPT"),
                       dict(failure=dict(check="L8",rule="workspace check")),
                       dict(failure=dict(check="L3",rule="no added test"))):
            with self.subTest(change=change):
                self.assertFalse(eligible({**block,**change}))
                self.assertIsNone(repair_token({**block,**change}))
        with self.assertRaisesRegex(ValueError,"refused an eligible repair"):
            repair_token({k:v for k,v in block.items() if k!="retry"})

    def test_ledger_corruption_during_repair_is_infra(self):
        def provider(folder, feedback):
            [slot]=(folder/"ledger").glob("retry-*")
            slot.write_text("{")
            return {"fee.cjs":b"module.exports=n=>Math.floor(n/10)\n"}
        with tempfile.TemporaryDirectory(dir=HERE) as tmp:
            results=demo(Path(tmp),provider=provider)
            self.assertEqual(results[1]["attempt"]["status"],"infra")
            self.assertIn("ledger",results[1]["infra"])
            self.assertEqual(list((Path(tmp)/"ledger").glob("*.spent")),[])


if __name__ == "__main__":
    unittest.main()
