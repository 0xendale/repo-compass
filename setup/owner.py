"""Project-local owner entry. Do not install this module in the candidate."""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lifecycle import Session, ensure
from notes import Notes


def operate(recipe, args):
    ensure(re.fullmatch(r"[a-z][a-z0-9-]{0,39}", args.name), "simple pilot name required")
    session = Session(recipe, Path.cwd()/args.name)
    if args.action == "plan":
        return session.plan()
    ensure(args.reviewed == session.plan()["digest"], "review the current plan first")
    if args.action == "apply":
        if session.root.exists():
            raise FileExistsError("choose a new copy")
        baseline = recipe.baseline(session.base, session.root.parent)
        session.apply(args.reviewed)
        return dict(kind="compass.apply/1", plan=args.reviewed, baseline=baseline,
                    setup=session.plan()["setup"], next_task=recipe.edit)
    session.approved = args.reviewed
    previous = json.load(sys.stdin) if args.recheck else None
    ensure(not args.recheck or type(previous) is dict, "expected one check receipt")
    return session.check(previous)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("plan", "apply", "check"))
    parser.add_argument("mode", choices=("adopt", "init"))
    parser.add_argument("name")
    parser.add_argument("--reviewed")
    parser.add_argument("--recheck", action="store_true")
    args = parser.parse_args()
    try:
        ensure(not args.recheck or args.action == "check", "recheck requires check")
        result = operate(Notes(args.mode), args)
    except (ValueError, OSError, KeyError, TypeError) as exc:
        result = {"kind":"compass.error/1", "decision":"BLOCK", "reason":str(exc)}
    print(json.dumps(result, indent=2, ensure_ascii=False))
    sys.exit(2 if result.get("decision") == "BLOCK" else int(result.get("decision") == "REJECT"))
