"""Exercise the same Bash dispatch as the project PreToolUse hook."""
from pathlib import Path
import re
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import workspace


class Bash(unittest.TestCase):
    def invoke(self, command, cwd=None):
        workspace.guard({"protected":{"tests/fee.cjs":{}, "custom.txt":{}}},
                        {"tool_name":"Bash", "cwd":str(cwd or Path.cwd()),
                         "tool_input":{"command":command}})

    def test_matcher(self):
        matcher = workspace.hook("digest")["hooks"]["PreToolUse"][0]["matcher"]
        self.assertTrue(re.fullmatch(matcher, "Bash"))

    def test_protected(self):
        for cmd in ["echo >tests/fee.cjs", "echo >> tests/fee.cjs", "echo a | tee -a tests/fee.cjs",
                    "sed -i '' 's/19/18/' tests/fee.cjs", "perl -pi -e 's/19/18/' tests/fee.cjs",
                    "cp src/a tests/fee.cjs", "mv src/a tests/fee.cjs", "mv tests/fee.cjs src/a",
                    "rm tests/fee.cjs", "ln -s src/a tests/fee.cjs", "truncate -s 0 tests/fee.cjs",
                    "chmod 644 tests/fee.cjs", "git checkout -- tests/fee.cjs",
                    "git restore tests/fee.cjs", "git rm tests/fee.cjs", "git mv tests/fee.cjs src/b",
                    "cd setup && echo >> ../tests/fee.cjs", "rm custom.txt", "echo > 'Tests/a b'",
                    "echo > .compass/protected.txt", "rm -r tests"]:
            with self.subTest(cmd=cmd), self.assertRaisesRegex(ValueError,"protected path"):
                self.invoke(cmd)
        with self.assertRaisesRegex(ValueError,"protected path"):
            self.invoke("echo >> ../tests/fee.cjs", Path.cwd()/"setup")

    def test_bsd_sed(self):
        with self.assertRaisesRegex(ValueError, "^tests/fee.cjs:1 protected path$"):
            self.invoke("sed -i '' 's/19/18/' tests/fee.cjs")
        self.invoke("sed -i '' 's/19/18/' src/fee.cjs")

    def test_ambiguous(self):
        for cmd in ["eval 'echo > tests/fee.cjs'", "bash -c 'rm tests/fee.cjs'",
                    'p=tests/fee.cjs; echo > "$p"', """python -c "open('tests/fee.cjs','w')" """]:
            with self.subTest(cmd=cmd), self.assertRaisesRegex(ValueError, "ambiguous"):
                self.invoke(cmd)

    def test_allowed(self):
        for cmd in ["cat tests/fee.cjs", "grep -n fee tests/fee.cjs", "npm test", "npm run test",
                    "cat tests/fee.cjs | grep fee", "echo >> src/fee.cjs", "cp tests/fee.cjs src/copy"]:
            with self.subTest(cmd=cmd):
                self.invoke(cmd)


if __name__ == "__main__":
    unittest.main()
