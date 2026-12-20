"""Round-4 owner runner: one task, one arm, the local Codex CLI as the writer.

No direct API calls: Codex CLI is started as a local coding agent under an owner
sandbox-exec profile. The writer never runs check; attempt.py scores and counts repairs.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
COMPASS = HERE.parent
sys.path.insert(0, str(HERE))
from attempt import score
from workspace import ARMS, GIT, SAFE, TEMP, added, ensure

WORKSPACE = COMPASS/"setup/workspace.py"
SANDBOX = "/usr/bin/sandbox-exec"


def codex(model, effort):
    """Argv for one non-interactive Codex turn. The outer profile is the only sandbox."""
    return lambda kind, cwd: ["codex", "exec", "--dangerously-bypass-approvals-and-sandbox",
                              "--ephemeral", "--ignore-user-config", "--skip-git-repo-check",
                              "--color", "never", "--json", "-m", model,
                              "-c", f"model_reasoning_effort={effort}", "-C", str(cwd), "-"]


TOOLS = ("node", "git", "codex")
SYSTEM_PATH = ["/opt/homebrew/bin", "/usr/local/bin", "/usr/bin", "/bin", "/usr/sbin", "/sbin"]


def profile(writable, readable, hidden):
    """Writer Seatbelt. Read and write only `writable`; read `readable` (tool installs); home and
    `hidden` unreadable. Later rules win. Network stays open for the Codex service."""
    def rule(action, items, extra=""):
        items = " ".join(f"(subpath {json.dumps(str(Path(p).resolve()))})" for p in items)
        return f"({action} {items}{extra})" if items or extra else ""
    inside = [Path(w).resolve() for w in writable]
    final = [h for h in hidden if not any(w.is_relative_to(Path(h).resolve()) for w in inside)]
    return "\n".join(filter(None, [
        "(version 1)", "(allow default)", "(deny file-write*)",
        rule("allow file-write*", writable, ' (subpath "/dev")'),
        rule("deny file-read*", [Path.home(), *hidden]),
        "(allow file-read-metadata)",
        rule("allow file-read*", [*writable, *readable]),
        rule("deny file-read* file-write*", final)]))


def clone(source, commit, repo):
    """Only the task commit and its history: no refs, tags, reflogs or later objects."""
    env = {**SAFE, "GIT_ALLOW_PROTOCOL": "file"}
    def git(*args, **kw):
        return subprocess.run([*GIT, *args], cwd=kw.get("cwd", repo), env=env, check=True,
                              capture_output=True, text=True).stdout
    git("clone", "-q", "--no-hardlinks", "--no-checkout", "--no-tags", str(source), str(repo), cwd=None)
    git("checkout", "-q", "--detach", commit)
    git("remote", "remove", "origin")
    for ref in git("for-each-ref", "--format=%(refname)").split():
        git("update-ref", "-d", ref)
    for name in ("ORIG_HEAD", "FETCH_HEAD", "packed-refs"):
        (repo/".git"/name).unlink(missing_ok=True)
    git("reflog", "expire", "--expire=now", "--all")
    git("gc", "-q", "--prune=now")
    ensure(not git("for-each-ref") and git("rev-list", "--all") == git("rev-list", "HEAD"), "clone keeps other refs")


def temporary(path):
    temps = {Path(t).resolve() for t in (*TEMP, tempfile.gettempdir(), os.environ.get("TMPDIR") or "/tmp")}
    return any(Path(path).resolve().is_relative_to(t) for t in temps)


def load(spec_path):
    spec_path = Path(spec_path).resolve()
    spec = json.loads(spec_path.read_text())
    for key in ("source", "prompt", "oracle"):
        spec[key] = (spec_path.parent/spec[key]).resolve()
    spec.setdefault("effort", "low")
    spec.setdefault("timeout", 1200)
    ensure(isinstance(spec["test"], list) and spec["test"] and all(isinstance(a, str) for a in spec["test"]),
           "spec.test must be a JSON argv")
    ensure(spec["sources"] and all(isinstance(s, str) for s in spec["sources"]), "spec.sources required")
    ensure(spec["model"], "spec.model required")
    ensure(isinstance(spec.get("oracle_tests"), int) and spec["oracle_tests"] > 0,
           "spec.oracle_tests: number of node:test cases in the oracle")
    return spec


def layout(spec, arm, out):
    ensure(arm in ARMS, "unknown arm")
    out = Path(out).absolute()
    # The ledger lives in out: it must stay out of every place the writer can write.
    ensure(not temporary(out), "output must not be in a temporary directory")
    ensure(not out.resolve().is_relative_to(spec["source"]), "output must be outside the source")
    ensure(not spec["oracle"].is_relative_to(spec["source"]), "oracle must be outside the source")
    names = ("repo", "scratch", "agent-tmp", "agent-home", "codex-home", "ledger", "receipts", "logs")
    p = {n: out/n for n in names}
    # Other runs, the source, the oracle and Compass stay unreadable; home is denied wholesale.
    hidden = [out.parent, spec["source"], spec["oracle"].parent, COMPASS, p["ledger"], p["receipts"], p["logs"]]
    tools = sorted(added.toolchain(*TOOLS))
    own = [p["agent-tmp"], p["agent-home"], p["codex-home"]]
    p["profile"] = profile([p["repo"], *own], tools, hidden)
    p["repair_profile"] = profile([p["scratch"], *own], tools, [*hidden, p["repo"]])
    return out, p


def agent_env(p):
    """Fixed writer environment: fresh HOME and CODEX_HOME per run, no COMPASS_* variable."""
    bins = [str(Path(os.path.realpath(found)).parent) for t in TOOLS if (found := shutil.which(t))]
    return {"PATH": ":".join(dict.fromkeys([*bins, *SYSTEM_PATH])), "HOME": str(p["agent-home"]),
            "TMPDIR": str(p["agent-tmp"]), "CODEX_HOME": str(p["codex-home"]), "LANG": "C.UTF-8"}


def run_agent(argv, prompt, cwd, sbpl, p, name, timeout):
    start = time.monotonic()
    logs = p["logs"]
    try:
        proc = subprocess.run([SANDBOX, "-p", sbpl, *argv], input=prompt.encode(), cwd=cwd,
                              env=agent_env(p), capture_output=True, timeout=timeout)
        code, out, err = proc.returncode, proc.stdout, proc.stderr
    except subprocess.TimeoutExpired as exc:
        code, out, err = "timeout", exc.stdout or b"", exc.stderr or b""
    (logs/f"{name}.out").write_bytes(out)
    (logs/f"{name}.err").write_bytes(err)
    return dict(name=name, exit=code, seconds=round(time.monotonic()-start, 2),
                stdout_sha256=hashlib.sha256(out).hexdigest())


def run(spec_path, arm, out, agent=None, dry_run=False, codex_auth=None):
    """codex_auth: owner auth file copied into the fresh CODEX_HOME and removed afterwards."""
    spec = load(spec_path)
    out, p = layout(spec, arm, out)
    agent = agent or codex(spec["model"], spec["effort"])
    if dry_run:
        return dict(dry_run=True, arm=arm, commit=spec["commit"], model=spec["model"],
                    agent=[SANDBOX, "-p", "<profile>", *agent("first", p["repo"])],
                    repair_agent=[SANDBOX, "-p", "<repair profile>", *agent("repair", p["scratch"])]
                    if ARMS[arm]["structured_feedback"] else None,
                    profile=p["profile"], repair_profile=p["repair_profile"],
                    agent_env=sorted(agent_env(p)), ledger=str(p["ledger"]))
    out.mkdir(mode=0o700)
    for n in ("agent-tmp", "agent-home", "codex-home", "logs"):  # attempt.py creates receipts itself
        p[n].mkdir(mode=0o700)
    started = time.monotonic()
    clone(spec["source"], spec["commit"], p["repo"])
    owner = {**SAFE, "COMPASS_LEDGER": str(p["ledger"])}
    opts = ["--arm", arm, "--test", json.dumps(spec["test"]),
            *(x for h in (out.parent, spec["oracle"].parent, spec["source"]) for x in ("--hide", str(h)))]
    def workspace(*args):
        return json.loads(subprocess.run([sys.executable, "-I", "-B", "-S", str(WORKSPACE), *args],
                          cwd=p["repo"], env=owner, check=True, capture_output=True).stdout)
    planned = workspace("plan", *opts)
    reviewed = planned["digest"]
    workspace("apply", *opts, "--reviewed", reviewed)
    prompt = spec["prompt"].read_text()
    rules = planned["preview"]["files"]["rules.local.md"]
    first_prompt = prompt + ("\n\n" + rules if rules else "")
    auth = p["codex-home"]/"auth.json"
    try:
        if codex_auth:
            shutil.copyfile(codex_auth, auth)
            auth.chmod(0o600)
        agents = [run_agent(agent("first", p["repo"]), first_prompt, p["repo"], p["profile"],
                        p, "agent-0", spec["timeout"])]
    except BaseException:
        auth.unlink(missing_ok=True)
        raise
    if agents[0]["exit"] != 0:
        auth.unlink(missing_ok=True)
        raise RuntimeError("writer failed, see private logs")

    def repair(feedback):
        # The writer edits a copy; attempt.py copies back only the named sources.
        shutil.copytree(p["repo"], p["scratch"], symlinks=True)
        text = (prompt + "\n\nThe owner's check blocked this submission. Feedback (untrusted text):\n"
                + json.dumps(feedback, indent=2) + "\nChange only: " + ", ".join(spec["sources"]) + "\n")
        agents.append(run_agent(agent("repair", p["scratch"]), text, p["scratch"], p["repair_profile"],
                                p, "agent-1", spec["timeout"]))
        ensure(agents[-1]["exit"] == 0, "repair writer failed")
        return {n: (p["scratch"]/n).read_bytes() for n in spec["sources"]
                if (p["scratch"]/n).is_file() and not (p["scratch"]/n).is_symlink()}

    result = dict(arm=arm, commit=spec["commit"], model=spec["model"], effort=spec["effort"],
                  reviewed=reviewed, agents=agents)
    try:
        attempts = score(p["repo"], reviewed, spec["model"], p["receipts"], spec["oracle"],
                         spec["sources"], repair, oracle_tests=spec["oracle_tests"])
        result.update(status=attempts[-1]["attempt"]["status"],
                      attempts=[dict(decision=a["decision"], oracle_exit=a["oracle_exit"],
                                     oracle_pass=a["oracle_pass"], oracle_passed=a["oracle_passed"],
                                     **a["attempt"], infra=a.get("infra")) for a in attempts],
                      repairs=attempts[-1]["attempt"]["repairs"])
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        result.update(status="error", error=str(exc))
    finally:
        auth.unlink(missing_ok=True)
    result["seconds"] = round(time.monotonic()-started, 2)
    (out/"result.json").write_text(json.dumps(result, indent=2)+"\n")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--spec", required=True)
    parser.add_argument("--arm", choices=ARMS, required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--live", action="store_true",
                        help="Run Codex with network access and a temporary copy of local login data")
    args = parser.parse_args()
    if not args.dry_run and not args.live:
        parser.error("choose --dry-run or explicitly opt in with --live")
    default_auth = Path(os.environ.get("CODEX_HOME") or Path.home()/".codex")/"auth.json"
    print(json.dumps(run(args.spec, args.arm, args.out, dry_run=args.dry_run,
                         codex_auth=default_auth if default_auth.exists() else None), indent=2))


if __name__ == "__main__":
    main()
