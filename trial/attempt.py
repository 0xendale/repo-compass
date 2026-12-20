"""Owner-side scoring for one submission. Import from a trusted checkout."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

SETUP = Path(__file__).resolve().parents[1]/"setup"
sys.path.insert(0, str(SETUP))
from workspace import GIT, SAFE, added, digest, ensure, fingerprint, kind


def eligible(record):
    """attempt.py decides repairs; the gate's ledger token is a second key only."""
    failure = record.get("failure") or {}
    return (record.get("arm")=="E" and record.get("decision")=="BLOCK" and "infra" not in record
            and failure.get("check") not in (None,"L8") and failure.get("rule")!="no added test")


def repair_token(record):
    if not eligible(record):
        return None
    ensure(record.get("retry"), "gate refused an eligible repair: "+str(record.get("retry_denied")))
    return record["retry"]


def judge(oracle, expected, hidden, repo):
    """The oracle is a node:test file read through the owner reporter inside the candidate sandbox.
    It passes only if exactly `expected` cases ran and passed: an early process.exit or a missing
    case fails, whatever the exit code."""
    result = added.run(str(oracle), hidden, files=[oracle], timeout=60, cwd=repo)
    passed = sum(c["status"] == "pass" for c in result["cases"])
    result.update(passed=passed, ok="error" not in result and not result.get("infra")
                  and passed == expected == len(result["cases"])
                  and (result.get("summary") or {}).get("passed") == expected)
    return result


def score(repo, reviewed, model, output, oracle, sources, repair, oracle_tests=None):
    """Score every snapshot. Only the gate's feedback reaches the patch provider."""
    ensure(isinstance(oracle_tests, int) and oracle_tests > 0, "oracle_tests: expected number of oracle cases")
    repo = Path(repo).resolve()
    output = Path(output).resolve()
    ensure(not output.is_relative_to(repo), "keep evidence outside candidate")
    output.mkdir(mode=0o700)
    oracle = Path(oracle).resolve()
    ensure(not oracle.is_relative_to(repo), "external oracle required")
    oracle_hash = fingerprint(oracle)
    plan = json.loads((repo/".compass/plan.json").read_bytes())
    ensure(digest(plan)==reviewed, "unreviewed plan")
    base = plan["base"]
    secret = [plan["ledger"], *plan.get("hidden", []), output]

    def diff():
        cmd = [*GIT,"diff","--binary","--no-ext-diff","--no-textconv"]
        patch = subprocess.check_output([*cmd,base,"--"],cwd=repo,env=SAFE)
        others = subprocess.check_output([*GIT,"ls-files","--others","--exclude-standard","-z"],
                                         cwd=repo,env=SAFE)
        for path in filter(None,others.split(b"\0")):
            name = os.fsdecode(path)
            fingerprint(repo/name)
            p = subprocess.run([*cmd,"--no-index","--",os.devnull,name],cwd=repo,env=SAFE,
                               capture_output=True)
            ensure(p.returncode in (0,1), "cannot capture untracked diff")
            patch += p.stdout
        return patch

    def attempt(index, retry=None):
        # One repair at most, counted here and nowhere else.
        ensure(index in (0,1) and (retry is None) == (index == 0), "attempt budget exceeded")
        prefix = output/str(index)
        patch = diff()
        prefix.with_suffix(".diff").write_bytes(patch)
        cmd = [sys.executable,"-IBS",str(SETUP/"workspace.py"),"check",
               "--reviewed",reviewed,"--model",model]
        if retry:
            cmd.extend(["--retry",retry])
        gate = subprocess.run(cmd,cwd=repo,env=SAFE,capture_output=True)
        prefix.with_suffix(".stderr").write_bytes(gate.stderr)
        record = json.loads(gate.stdout)
        ensure(record.get("base")==base and gate.returncode in (0,2), "gate unavailable")
        ensure(oracle_hash==fingerprint(oracle) and diff()==patch, "snapshot or oracle drift")
        # Independent owner program. No oracle output enters a repair prompt.
        verdict = judge(oracle, oracle_tests, secret, repo)
        prefix.with_suffix(".oracle.out").write_text(json.dumps(
            {k: verdict.get(k) for k in ("cases","summary","output","error","exit")},indent=2)+"\n")
        prefix.with_suffix(".oracle.err").write_text(verdict.get("stderr",""))
        status = "infra" if "infra" in record else "final" if index or not eligible(record) else "repair"
        if index and status != "infra":
            ensure(record.get("repairs")==1 and record.get("previous")==first["time_ns"],
                   "gate receipt disagrees with attempt count")
        record.update(oracle_exit=verdict["exit"],oracle_pass=verdict["ok"],oracle_passed=verdict["passed"],
                      oracle_sha256=oracle_hash["sha256"],
                      diff_sha256=hashlib.sha256(patch).hexdigest(),
                      attempt=dict(index=index,repairs=index,status=status,counted_by="attempt.py"))
        prefix.with_suffix(".json").write_text(json.dumps(record,indent=2)+"\n")
        ensure(diff()==patch and oracle_hash==fingerprint(oracle), "oracle changed evaluation state")
        return record

    first = attempt(0)
    token = repair_token(first)
    if token is None:
        return [first]
    # Only explicitly named source preimages can receive replacement bytes.
    paths = {}
    for name in sources:
        path = repo/name
        ensure(path.resolve()==path and path.is_relative_to(repo) and str(path.relative_to(repo))==name
               and not any(part.startswith(".") for part in Path(name).parts) and not kind(name)
               and name.casefold() not in {p.casefold() for p in plan["protected"]}
               and not Path(name.casefold()).is_relative_to(added.ZONE),
               "source edit outside approved scope")
        paths[name] = fingerprint(path)
    preimage = diff()
    replacements = repair(dict(first["feedback"]))
    ensure(diff()==preimage and fingerprint(oracle)==oracle_hash, "provider modified evaluation state")
    ensure(replacements and replacements.keys() <= paths.keys(), "unapproved repair path")
    for name, data in replacements.items():
        ensure(isinstance(data,bytes) and fingerprint(repo/name)==paths[name], "stale source")
    for name, data in replacements.items():
        (repo/name).write_bytes(data)
    return [first, attempt(1,token)]
