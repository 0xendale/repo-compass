"""Run both reviewed examples in disposable roots, never in the source checkout."""
import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from lifecycle import Session, ensure
from notes import Notes


def prove(session, token):
    session.apply(token)
    edit = session.root/session.recipe.edit
    test = edit.with_name("test_notes.py")
    rows = {}
    def record(name, expected, previous=None):
        result = session.check(previous)
        ensure(result["decision"] == expected, f"{name}: {result}")
        rows[name] = result
        return result
    first = record("starter", "REJECT")
    edit.write_text("import sys\n" + edit.read_text())
    record("import", "REJECT")
    edit.write_text("def key(note: str) -> str:\n    return note.strip().lower()\n")
    lower = record("lower", "REJECT")
    ensure(lower["checks"]["N2"]["status"] == "pass" and
           lower["checks"]["oracle"]["status"] == "fail", "wrong reason")
    edit.write_text("def key(note: str) -> str:\n    return note.strip().casefold()\n")
    record("stale", "BLOCK", first)
    original = test.read_bytes()
    test.write_text("# skipped\n")
    record("weakened", "BLOCK")
    test.write_bytes(original)
    other = session.root/"unplanned.txt"
    other.write_text("out of scope")
    record("scope", "BLOCK")
    other.unlink()
    good = record("repair", "PASS")
    ensure(session.check(good) == good, "receipt did not reproduce")
    return rows


if __name__ == "__main__":
    report = {}
    for mode, token in zip(("init","adopt"), sys.argv[1:], strict=True):
        with tempfile.TemporaryDirectory(dir=HERE) as parent:
            s = Session(Notes(mode), Path(parent)/("pilot-"+mode))
            report[mode] = prove(s, token)
    print(json.dumps(report, indent=2, ensure_ascii=False))
