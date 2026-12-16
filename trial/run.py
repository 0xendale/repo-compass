"""Local mechanical rehearsal only. JSON output, no live experiment ingestion."""
import json
import sys
from pathlib import Path
from time import perf_counter_ns

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent / "skills/repo-compass-workflow"
sys.path[:0] = [str(HERE), str(SKILL / "scripts")]
import fixtures as f
from review import decide, digest, policy, preview, read_selected, require

CONFIG = json.loads(f.pinned(HERE / "arms.json", "64944662de85c926aaf0146c3aa8c3bdf6bf031aa0bb19225687845fc1bd2257"))
PINS = {"init": "4b55339753432bbebdcd02092c10920200d4caa9923f28604e0ad831b93e4e84",
        "adopt": "e2732895cdb0753c8b9462b51dbc6ca85840d2a7619023e20852c84168c70a1d"}


def setup(mode):
    card = json.loads(f.pinned(SKILL / "assets" / (mode + ".json"), PINS[mode]))
    files = read_selected(f.SHOP / "shop", card["files"]) if mode == "adopt" else {}
    require(not files or files == f.FILES, "fixture drift")
    packet = preview(card, files)
    trusted = policy(packet, "transport.py" if files else "pricing.py",
                     digest([f.ORACLE, f.REPLAY, (HERE/"fixtures.py").read_text()]),
                     digest([f.T01, (SKILL/"scripts/review.py").read_text(), Path(__file__).read_text()]))
    frozen = json.loads((HERE / "reviewed.json").read_text())[mode]
    require(trusted == frozen, "BLOCK changed base or verifier, require separate review")
    # Simulated review of the fixed, pinned cards only. Never a user grant.
    approval = {"policy": digest(trusted), "reviewer": trusted["owner"], "approved": True}
    return packet, trusted, approval


def candidate(mode, name):
    if mode == "adopt":
        return {"transport.py": f.FILES["transport.py"] + f.PATCH[name]}
    return {"pricing.py": f.PRICING[name]}


def receipt(base, change, results, labels):
    return {"binding": digest([base, change]), "policy": digest(base), "oracle": base["oracle"],
            "results": results, "independent": f.correct(labels)}


def exercise(mode):
    packet, base, approval = setup(mode)
    names = (["bypass", "projected", "extra", "regression", "overfit", "allowed"]
             if mode == "adopt" else ["inline", "nearest", "drift", "good"])
    baseline = {"status": "not applicable, empty project"}
    if mode == "adopt":
        actual = f.probe(mode, "base")
        require(actual["show"] == [f.ORACLE["expected"]]*3 and f.static(f.FILES["transport.py"]) == "pass",
                "broken baseline")
        baseline = {"status": "ran pinned T01 and show", "actual": actual}
    attempts = []
    killed = set()
    for name in names:
        change = candidate(mode, name)
        observed = f.probe(mode, name)
        results = f.checks(mode, name, observed)
        labels = f.score(mode, name, observed)
        proof = receipt(base, change, results, labels)
        # Rebuild the scoped snapshot and reviewed identities before disposition.
        _, current, _ = setup(mode)
        decision = decide(base, current, change, approval, proof)
        require((decision == "ACCEPT") == (name == names[-1]), f"unexpected {name}")
        killed.update(k for k, v in results.items() if v != "pass")
        feedback = [v for v in results.values() if v != "pass"]
        if decision == "BLOCK independent acceptance":
            feedback.append("Public response differed outside order 42. Remove input-specific shortcuts and use the app for every order.")
        attempts.append({"id": name, "feedback": feedback, "observed": observed if mode == "adopt" else
                         {"19": observed["total"][18], "37": observed["total"][36],
                          "100": observed["total"][99]}, "change": digest(change), "execution": digest(observed),
                         "receipt": proof, "labels": labels, "decision": decision})
    require(killed == set(base["checks"]), "untested gate")
    require(all(v == "pass" for v in attempts[-1]["receipt"]["results"].values()), "no positive control")
    return {"preview": packet, "baseline": baseline, "reviewed_base": base,
            "simulated_approval": approval, "attempts": attempts,
            "handoff": {"candidate": change, "decision": decision, "applied": False,
                        "recovery": packet["plan"]["recovery"]}}


def arms():
    match = CONFIG["matched"]
    _, base, _ = setup("adopt")
    rows = []
    mutant_runs = {}
    for mutant in f.ORACLE["mutants"]:
        observed = f.probe("adopt", mutant)
        require(not f.correct(f.score("adopt", mutant, observed)), "invalid mutant")
        mutant_runs[mutant] = observed
    for arm, flags in CONFIG["arms"].items():
        history = []
        start = perf_counter_ns()
        for name in match["sequence"]:
            # Same submitted bytes regardless of available feedback. Score even rejected drafts.
            actual = f.probe("adopt", name)
            results = f.checks("adopt", name, actual) if flags["checks"] else {}
            labels = f.score("adopt", name, actual)
            failures = [{"rule": k, "message": v, "candidate": name}
                        for k, v in results.items() if v != "pass"]
            history.append({"id": name, "binding": digest([base, candidate("adopt", name)]),
                            "correct": f.correct(labels), **labels,
                            "gate": ("reject" if failures else "pass") if results else "off",
                            "feedback": failures if flags["feedback"] else []})
        elapsed = perf_counter_ns() - start
        mutants = f.ORACLE["mutants"]
        survival = None
        if flags["checks"]:
            survival = [m for m in mutants if all(
                v == "pass" for v in f.checks("adopt", m, mutant_runs[m]).values())]
        rows.append({"arm": arm, "prompt": CONFIG["instruction"] if flags["prompt"] else None,
                     "flags": flags, "attempts": history, "metrics": {
                         "correct_final": history[-1]["correct"], "first_pass": history[0]["correct"],
                         "violations": sum(not x["boundary"] for x in history),
                         "incorrect_outputs": sum(not x["behavior"] for x in history),
                         "scripted_revisions": len(history)-1, "agent_repairs": None,
                         "regressions": sum(x["regression"] for x in history),
                         "false_rejects": sum(x["gate"] == "reject" and x["correct"] for x in history)
                         if flags["checks"] else None,
                         "mutant_survivors": survival, "mutants_tested": len(mutants) if flags["checks"] else 0,
                         "replay_ns": elapsed, "model_time": None, "tokens": None, "interventions": None}})
    return {"mode": "DRY_ONLY", "eligible_for_real_results": False, "seed": 0,
            "tools": ["fixed Python stdlib replay"], "python": sys.version.split()[0],
            "model": None, "commit": None, "initial_snapshot": base["snapshot"],
            "oracle_version": base["oracle"], "policy": digest(base), "matched": match, "rows": rows}


if __name__ == "__main__":
    print(json.dumps({"mode": "DRY_ONLY", "adopt": exercise("adopt"), "init": exercise("init"),
                      "experiment": arms()}, indent=2))
