"""Reviewed Python adapter for the Compass workflow and an empty project."""
import itertools
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from lifecycle import create, digest, ensure, failure
from notes_test import inspect_key
import oracle

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PIN = "e03f012dfe0c50e9fb5c38052e4428b12afaa0da9ddc2e75dd24676c51df882e"
PREFIX = "skills/repo-compass-workflow/scripts/"
VALIDATE = """    for notes in notes_by_check.values():
        if len({key(note) for note in notes}) != len(notes):
            raise ValueError("duplicate prerequisite")
"""
STARTER = '''from note_key import key


def checked_prerequisites(notes_by_check, checks):
    if not isinstance(notes_by_check, dict) or not notes_by_check.keys() <= set(checks):
        raise ValueError("unknown check")
    for notes in notes_by_check.values():
        if not isinstance(notes, list) or not notes or not all(
                isinstance(note, str) and note.strip() and note.isprintable() for note in notes):
            raise ValueError("invalid prerequisites")
''' + VALIDATE + '    return notes_by_check\n'
PROBE = """
import json, sys
sys.path.insert(0, ".")
from bundle import checked_prerequisites
answers = []
for pair in json.load(sys.stdin):
    try:
        answers.append(checked_prerequisites({"lint":pair}, ["lint"]))
    except ValueError:
        answers.append("duplicate")
print(json.dumps(answers))
"""


ADOPT_FILES = (
    "skills/repo-compass-workflow/scripts/bundle.py",
    "skills/repo-compass-workflow/scripts/review.py",
    "skills/repo-compass-workflow/assets/adopt.json",
    "skills/repo-compass-workflow/assets/init.json",
    "trial/test_bundle.py",
    "synthetic-guardrail/shop/transport.py",
    "synthetic-guardrail/shop/app.py",
    "synthetic-guardrail/shop/storage.py",
)


def run(folder, *args, data=""):
    try:
        result = subprocess.run([sys.executable, "-I", "-B", "-S", *args], cwd=folder,
                                input=data, capture_output=True, text=True, env={}, timeout=20)
    except subprocess.TimeoutExpired as exc:
        raise TimeoutError("trusted check timed out") from exc
    return result.returncode, result.stdout, result.stderr


class Notes:
    required = ("N1", "N2", "regression", "oracle")
    intent = dict(owner="repository owner", scope="case-insensitive duplicate notes per check",
                  exclude="locale tailoring, rewriting notes or changing policy",
                  good=["A B", "AB"], bad=[" Build ", "build"], recovery="discard isolated copy")

    def __init__(self, mode):
        ensure(mode in ("init", "adopt"), "mode")
        self.mode = mode
        self.revision = PIN if mode == "adopt" else "empty"
        self.prefix = PREFIX if mode == "adopt" else ""
        self.edit = self.prefix + "note_key.py"

    def base(self):
        if self.mode == "init":
            return {}
        files = {name: (ROOT/name).read_text(encoding="utf-8") for name in ADOPT_FILES}
        ensure(digest(files) == PIN, "bundled Adopt inputs changed")
        return files

    def changes(self, base):
        path = self.prefix + "bundle.py"
        if base:
            text = base[path].replace("from review import", "from note_key import key\nfrom review import")
            text = text.replace("    return notes_by_check\n", VALIDATE + "    return notes_by_check\n")
            ensure(text.count(VALIDATE) == 1, "unexpected integration point")
        else:
            text = STARTER
        command = "python3 -I -B -S -m unittest discover -s " + (self.prefix or ".")
        return {path: text, self.edit: (HERE/"note_key.py").read_text(),
                self.prefix+"test_notes.py": (HERE/"notes_test.py").read_text(),
                "AGENTS.md": (HERE/"agent.md").read_text() + "\n    " + command + "\n"}

    def controls(self):
        return {name: digest((HERE/name).read_text()) for name in
                ("owner.py", "lifecycle.py", "notes.py", "notes_test.py", "oracle.py", "agent.md", "note_key.py")}

    def baseline(self, files, parent):
        if self.mode == "init":
            return {"status": "not applicable", "reason": "empty base"}
        with tempfile.TemporaryDirectory(dir=parent) as tmp:
            folder = Path(tmp)/"original"
            create(folder, files)
            rc, _, log = run(folder, "trial/test_bundle.py")
            ensure(rc == 0 and "Ran 7 tests " in log and "skipped" not in log, "baseline unavailable")
            rc, out, _ = run(folder/PREFIX, "-c", PROBE, data=json.dumps([["Build", "build"]]))
            ensure(rc == 0 and json.loads(out) == [{"lint":["Build", "build"]}], "unexpected baseline")
            return {"status":"pass", "check":"trial/test_bundle.py", "tests":7,
                    "gap":"duplicate allowed", "observed":json.loads(out)}

    def verify(self, files, work):
        checks, errors = {}, []
        def record(key, ok, rule, sample, expected, actual, repair):
            checks[key] = dict(status="pass" if ok else "fail", observed=actual)
            if not ok:
                errors.append(failure(key, rule, sample, expected, actual, repair))
        source = files[self.edit]
        try:
            safe = len(source.encode()) <= 1024 and inspect_key(source) and inspect_key(source.encode())
        except (SyntaxError, RecursionError, ValueError):
            safe = False
        record("N1", safe, "pure typed key", self.edit, "one allowed return expression",
               "valid" if safe else "invalid shape", "Remove imports and keep the typed key signature.")
        if not safe:
            return checks, errors
        # Both decoded text and actual Python file syntax must satisfy N1.
        create(work, files)
        folder = work/self.prefix
        rc, _, log = run(work, "-m", "unittest", "discover", "-s", self.prefix or ".")
        ensure("Ran 1 test " in log and "ERROR" not in log and "skipped" not in log, "public check unavailable")
        record("N2", rc == 0, "reject equivalent notes", ["Build", "build"], "public test passes",
               "pass" if not rc else "public assertion failed", "Trim edges and fold case.")
        if self.mode == "adopt":
            rc, _, log = run(work, "trial/test_bundle.py")
            ensure("Ran 7 tests " in log and "skipped" not in log, "missing bundle suite")
            record("regression", rc == 0, "retain bundle checks", "trial/test_bundle.py", "pass",
                   "pass" if not rc else "failure", "Keep existing validation and export behavior.")
        else:
            rc, out, _ = run(folder, "-c", PROBE, data=json.dumps([[" "], ["A", "B"]]))
            actual = json.loads(out) if not rc else None
            record("regression", actual == ["duplicate", {"lint":["A","B"]}],
                   "invalid input rejected, order preserved", [[" "], ["A","B"]], "reject, preserve",
                   actual, "Keep input validation.")
        pairs = oracle.PAIRS + list(itertools.product(["é", "É", " x", "x", "ss", "ß"], repeat=2))
        pairs = [list(p) for p in pairs]
        rc, out, _ = run(folder, "-c", PROBE, data=json.dumps(pairs))
        ensure(rc == 0, "oracle probe unavailable")
        answers = json.loads(out)
        ensure(len(answers) == len(pairs), "incomplete observations")
        misses = [(p,a) for p,a in zip(pairs, answers) if a != oracle.expected(p)]
        pair, answer = misses[0] if misses else (pairs[0], answers[0])
        record("oracle", not misses, "Unicode equivalent notes", pair, oracle.expected(pair),
               answer, "Use casefold rather than ASCII-oriented lowercasing.")
        checks["oracle"].update(count=len(pairs), trace=digest([pairs, answers]), missed=len(misses))
        return checks, errors
