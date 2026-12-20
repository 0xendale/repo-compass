"""Owner operations on an ordinary local clone. Run from its root."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import tomllib

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import added
from bash_guard import guard_bash
from lifecycle import create, digest, ensure, failure

LOCAL = Path(".compass")
HISTORY = Path(".git/info/compass-history.jsonl")
EXCLUDE = Path(".git/info/exclude")
PROTOCOL = HERE.parent/"trial/live-protocol.json"
ARMS = json.loads(PROTOCOL.read_text())["arms"]
SAFE = {"PATH": os.environ["PATH"], "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull, "GIT_ALLOW_PROTOCOL": "", "GIT_OPTIONAL_LOCKS": "0"}
GIT = ["git","--no-lazy-fetch","-c","core.fsmonitor=false","-c","core.hooksPath=/dev/null"]
NO_STATIC = "không tìm thấy lint/typecheck; chỉ chạy git diff --check (khoảng trắng)"
AGENT = re.compile(r"^(agents(?:\.override)?\.md|claude\.md|gemini\.md|copilot-instructions\.md|"
                   r".*\.instructions\.md|\.cursorrules|\.windsurfrules|aider\.conf\.yml)$")
CONFIG = re.compile(r"^(?:\.?((?:es|style|markdown)lint|prettier|ruff|flake8|mypy|pylint|golangci|"
                    r"clippy|biome|pytest|vitest|jest|playwright|tsconfig|babel|tox|pre-commit|rubocop|"
                    r"travis|gitlab-ci|circleci|editorconfig|mocha|ava|cypress|karma|deno|bunfig).*|"
                    r"package(?:-lock)?\.json|.*\.lock|pnpm-lock.yaml|pyproject.toml|setup.cfg|setup.py|"
                    r"requirements.*txt|cargo.toml|go\.(mod|sum|work)|makefile|jenkinsfile|pom.xml|"
                    r"build.gradle.*|\.gitignore|\.gitattributes|azure-pipelines.yml|.*\.csproj)$")
TEMP = ("/tmp", "/private/tmp", "/var/folders", "/private/var/folders")
TEST = re.compile(r"(^test[_.-]|^conftest\.py$|[._-](test|spec)\.|tests?\.(java|kt|cs)$)")
INIT = {
    "first.test.cjs": """const assert = require('node:assert/strict');
const greet = require('../src/greet.cjs');
assert.equal(greet('Ada'), 'Hello, Ada!');
assert.equal(greet('Lin'), 'Hello, Lin!');
""",
    "bad.cjs": "module.exports = name => 'Hello, Ada!';\n"
}


class Infra(ValueError):
    """No verdict: the check could not run. Never issues or spends a repair."""


def git(*args):
    return subprocess.check_output([*GIT,*args], env=SAFE, stderr=subprocess.PIPE, timeout=30)


def head():
    return git("rev-parse","--verify","HEAD^{commit}").decode().strip()


def names(*args):
    return {os.fsdecode(p) for p in git(*args,"-z").split(b"\0") if p}


def kind(name):
    p = Path(name.casefold())
    dirs = set(p.parts[:-1])
    if re.match(r"^oracle(?:[._-]|$)", p.name) or dirs & {"oracle", "oracles"}:
        return "oracle"
    if AGENT.match(p.name) or dirs & {".claude",".cursor",".agents",".codex",".windsurf"}:
        return "agent"
    if dirs & {".github",".gitlab",".circleci",".buildkite","ci",".husky"}:
        return "ci"
    if dirs & {"tests","test","__tests__","spec","specs"} or TEST.search(p.name):
        return "test"
    if CONFIG.match(p.name):
        return "config"
    return None


def regular(path):
    for parent in path.parents:
        ensure(not parent.is_symlink(), "linked parent")
    info = path.lstat()
    ensure(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, f"{path}:1 unsafe file")
    return info


def fingerprint(name):
    path = Path(name)
    info = regular(path)
    with path.open("rb") as f:
        return {"sha256": hashlib.file_digest(f, "sha256").hexdigest(), "mode": info.st_mode}


def content(name):
    path = Path(name)
    ensure(regular(path).st_size <= 1048576, f"{name}:1 oversized metadata")
    return path.read_bytes().decode()


def verifier():
    return digest([Path(__file__).read_text(), (HERE/"lifecycle.py").read_text(), (HERE/"bash_guard.py").read_text(),
                   (HERE/"added.py").read_text(), added.REPORT.read_text(), ARMS])


def inventory(tracked, extra):
    ensure(set(extra) <= tracked, "extra protection requires tracked files")
    return {n: {"kind": kind(n) or "owner", **fingerprint(n)}
            for n in sorted(tracked) if kind(n) or n in extra}


def discover(paths):
    checks = []
    scripts = {}
    if "package.json" in paths:
        scripts = json.loads(content("package.json")).get("scripts", {})
        for key in ("lint", "typecheck", "test"):
            if key in scripts:
                checks.append(["L3" if key=="test" else "L2", ["npm","run",key]])
    if "typecheck" not in scripts and "tsconfig.json" in paths:
        checks.append(["L2", ["tsc","--noEmit","--project","tsconfig.json"]])
    if "lint" not in scripts and any(re.fullmatch(
            r"(?:eslint[.]config[.][cm]?[jt]s|[.]eslintrc(?:[.](?:[cm]?js|json|ya?ml))?)", p)
            for p in paths):
        checks.append(["L2", ["eslint","."]])
    if "Cargo.toml" in paths:
        checks.extend([["L2",["cargo","clippy","--offline","--locked"]],
                       ["L3",["cargo","test","--offline","--locked"]]])
    if "go.mod" in paths:
        checks.extend([["L2",["go","vet","-mod=readonly","./..."]],
                       ["L3",["go","test","-mod=readonly","./..."]]])
    tools = {}
    if "pyproject.toml" in paths:
        tools = tomllib.loads(content("pyproject.toml")).get("tool", {})
        checks.append(["L3",["python3","-B","-m","pytest","-p","no:cacheprovider"]])
    if "ruff" in tools or paths & {"ruff.toml",".ruff.toml"}:
        checks.append(["L2", ["ruff","check","--no-cache","."]])
    if "mypy" in tools or paths & {"mypy.ini",".mypy.ini"} or (
            "setup.cfg" in paths and re.search(r"(?m)^\[mypy\]\s*$", content("setup.cfg"))):
        checks.append(["L2", ["mypy","."]])
    checks.sort(key=lambda check: check[0])
    return checks, scripts


def conflicts(files, scripts):
    notes = ["# Owner review only", "", "Do not change shared rules without owner review."]
    ci_scripts = set()
    for n,v in files.items():
        if n.startswith(".github/workflows/") and n.endswith((".yml",".yaml")):
            ci_scripts.update(re.findall(r"npm run ([\w:.-]+)",content(n)))
    for n,v in files.items():
        if v["kind"] != "agent" or not n.lower().endswith((".md",".mdc",".txt",".cursorrules")):
            continue
        for i,line in enumerate(content(n).splitlines(),1):
            for key in re.findall(r"\bnpm run ([\w:.-]+)", line):
                if "package.json" in files and key not in scripts:
                    alternatives = ", ".join(sorted(ci_scripts & scripts.keys()))
                    notes.append(f"- {n}:{i} references npm run {key}, absent from root package.json. "
                                 f"Matching root scripts seen in CI: {alternatives or 'unknown'}. "
                                 "Confirm working directory and impact before proposing a correction.")
    return "\n".join(notes)+"\n"


def history():
    ensure(not HISTORY.parent.is_symlink(), "linked info directory")
    if not os.path.lexists(HISTORY):
        return []
    entries = [json.loads(line) for line in content(HISTORY).splitlines()]
    ensure(entries, "empty protection history")
    for entry in entries:
        ensure(re.fullmatch("[0-9a-f]{40,64}", entry["base"]), "invalid protection base")
    return entries


def protection(base, extra):
    # A new execution base cannot retire previously protected paths.
    entries = history()
    prior = {n for e in entries for n in e["extra"]}
    if not entries or set(extra) - prior:
        entries.append(dict(base=base, extra=sorted(set(extra) - prior)))
    return entries


def layer_table(checks, protected, arm):
    def commands(layer):
        parts = []
        for level, argv in checks:
            if level == layer:
                label = shlex.join(argv)
                parts.append(label.replace("|", "&#124;").replace("\n", " ").replace("\r", " "))
        return ", ".join(parts)

    lines = ["| Layer | File or command | Status | Reason |", "|---|---|---|---|"]
    def row(layer, source, status="active", reason=""):
        lines.append(f"| {layer} | {source} | {status} | {reason} |")

    row("L0 Specification & Intent", ".compass/intent.md", "cần owner", "Review scope and acceptance")
    agents = sum(v["kind"] == "agent" for v in protected.values())
    row("L1 Codebase Shape", ".compass/plan.json + protected.txt",
        reason=f"Read-only inventory, {len(protected)} protected, {agents} agent files")
    static = commands("L2")
    row("L2 Static Analysis", static or "—", "cần owner" if static else "deferred",
        "Review argv" if static else NO_STATIC)
    row("L3 Testing", (commands("L3") or "--test")+" + scripts/added/case-*.mjs", "cần owner",
        "Reviewed checks plus Node tests, empty or skipped blocks")
    for level, label, flag in [("L4", "Formal", "--formal"), ("L5", "Runtime/Simulation", "--runtime")]:
        cmd = commands(level)
        row(level+" "+label, cmd or flag, "cần owner" if cmd else "deferred",
            "Review tool and scope" if cmd else "No declared command")
    row("L6 Feedback", ".compass/runs/", reason="Structured feedback, one source retry" if arm=="E" else "Logging only")
    row("L7 Agent Judgment", "rules.local.md + proposals.md", "cần owner", "Owner decides")
    row("L8 Governance & Trust Boundary", "digest + Git diff + protected.txt", "cần owner",
        "Git gate primary, hook early warning and refusal only")
    return "\n".join(lines)+"\n"


def plan(args):
    ensure(not LOCAL.exists() and not LOCAL.is_symlink(), "workspace already exists")
    base = head()
    ensure(not git("status","--porcelain","--untracked-files=normal"), "start from a clean commit")
    tracked = names("ls-files","--cached")
    ensure(not any(n.startswith(".compass/") or n==".compass" for n in tracked), "tracked workspace")
    existing_tests = set(added.files())
    ensure(existing_tests <= tracked, "untracked added tests at approval")
    anchors = protection(base, set(args.protect) | existing_tests)
    inherited = {n for entry in anchors for n in entry["extra"]}
    protected = inventory(tracked, set(args.protect) | (inherited & tracked))
    checks,scripts = discover(tracked)
    if args.init:
        ensure(not tracked, "init needs an empty first commit")
        checks = [["L3",["node",".compass/first.test.cjs"]]]
    if args.test:
        ensure(not args.init, "init uses the starter test")
        checks = [c for c in checks if c[0] != "L3"] + [["L3", json.loads(s)] for s in args.test]
    if args.static:
        checks = [["L2",json.loads(s)] for s in args.static] + [c for c in checks if c[0] != "L2"]
    for layer, option in [("L4", args.formal), ("L5", args.runtime)]:
        if option:
            checks.append([layer, json.loads(option)])
    ensure(all(isinstance(a,list) and a and all(isinstance(x,str) and x for x in a)
               for _,a in checks), "expected nonempty JSON argv arrays")
    for layer, argv in checks:
        if layer == "L4":
            ensure(shutil.which(argv[0]), "formal tool unavailable")
    for layer, argv in checks:
        if argv[:2] == ["node", "--compass-count"]:
            ensure(layer == "L3" and len(argv) == 4 and re.fullmatch(r"[1-9][0-9]{0,5}", argv[2])
                   and argv[3] in protected and argv[3] in tracked and not argv[3].startswith("-")
                   and kind(argv[3]) == "test", "expected a positive count and tracked test file")
    checks.insert(0, ["auxiliary", [*GIT, "diff", "--check", base]])
    visible = ARMS[args.arm]["added_instruction"]
    intent = args.intent or ("Implement src/greet.cjs exporting greet(name) returning Hello, <name>!"
                             if args.init else "Confirm task scope and acceptance examples with the owner.")
    files = {"intent.md": "# Goal\n\n"+intent+"\n\n## Scope\n\n"+
             ("src/greet.cjs" if args.init else args.scope or "Owner to specify")+"\n\n## Acceptance\n\n"+
             ("Greet Ada and Lin exactly" if args.init else args.acceptance or "Owner to specify")+"\n",
             "layers.md": layer_table(checks, protected, args.arm),
             "rules.local.md": ("# Personal additions\n\nFollow all shared instructions first. "
                                "Report conflicting evidence to the owner. Cite changed files and checks.\n"
                                if visible else ""),
             "protected.txt": "".join(n+"\n" for n in protected),
             "proposals.md": conflicts(protected,scripts), **(INIT if args.init else {})}
    body = dict(version=2, base=base, arm=args.arm, layers=ARMS[args.arm], protected=protected,
                files=files, checks=checks, history=anchors,
                added_tests=dict(zone=str(added.ZONE),argv=added.COMMAND,timeout=12),
                scripts=scripts, local_exclude="/.compass/",
                verifier=verifier(), ledger=ledger_root(), hidden=hide(args.hide))
    return body


def install(body, reviewed):
    ensure(digest(body)==reviewed, "reviewed digest mismatch")
    ensure(not EXCLUDE.parent.is_symlink(), "linked info directory")
    if EXCLUDE.exists():
        regular(EXCLUDE)
    EXCLUDE.parent.mkdir(exist_ok=True)
    if not EXCLUDE.exists() or b"/.compass/" not in EXCLUDE.read_bytes().splitlines():
        with os.fdopen(os.open(EXCLUDE, os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW,
                               0o600), "ab") as f:
            f.write(b"\n/.compass/\n")
    ensure(git("check-ignore","--",".compass/intent.md"), "exclude ineffective")
    previous = history()
    if previous != body["history"]:
        ensure(previous == body["history"][:-1], "protection history changed")
        with os.fdopen(os.open(HISTORY, os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW,
                               0o600), "a") as stream:
            stream.write(json.dumps(body["history"][-1])+"\n")
    create(LOCAL, {**body["files"],"plan.json":json.dumps(body,indent=2)+"\n"})
    (LOCAL/"runs").mkdir(mode=0o700)


def approved(reviewed):
    body = json.loads(content(LOCAL/"plan.json"))
    ensure(digest(body)==reviewed, ".compass/plan.json:1 review mismatch")
    if body["verifier"]!=verifier():
        raise Infra("verifier changed")
    ensure(body["history"] == history(), "protection history changed")
    current = head()
    # Compare endpoints without rename folding so the old path remains visible.
    anchors = {body["base"]: set(body["protected"])}
    for entry in body["history"]:
        anchors.setdefault(entry["base"], set()).update(entry["extra"])
    for base, extra in anchors.items():
        if base == current:
            continue
        committed = names("diff","--no-ext-diff","--no-textconv","--no-renames",
                          "--name-only",base,current)
        for n in sorted(committed):
            ensure(not (kind(n) or n in extra), f"{n}:1 protected edit requires owner review")
    ensure(body["base"] == current, "stale base SHA")
    for n,expected in body["files"].items():
        ensure(content(LOCAL/n)==expected, f".compass/{n}:1 changed after approval")
    return body


def changes(body):
    base = body["base"]
    changed = set(added.files()) - body["protected"].keys()
    for args in ([],["--cached"]):
        changed.update(names("diff",*args,"--no-ext-diff","--no-textconv","--no-renames","--name-only",base))
    changed.update(names("ls-files","--others","--exclude-standard"))
    for n in sorted(changed):
        ensure(not (kind(n) or n in body["protected"] or n.startswith(".compass/")),
               f"{n}:1 protected edit requires owner review")
    staged = names("diff","--cached","--no-renames","--name-only",base)
    unstaged = names("diff","--no-renames","--name-only")
    ensure(not (staged & unstaged), "split index and working changes, reconcile before review")
    for n,prior in body["protected"].items():
        ensure(fingerprint(n)=={k:prior[k] for k in ("mode","sha256")}, f"{n}:1 protected drift")
    return {n: fingerprint(n) if os.path.lexists(n) else "deleted" for n in sorted(changed)}


def guard(body,event):
    if event["tool_name"] == "Bash":
        return guard_bash(event["tool_input"]["command"], event["cwd"], body["protected"], kind)
    ensure(event["tool_name"] in ("Write","Edit","MultiEdit","NotebookEdit"),"unsupported writer")
    data = event["tool_input"]
    name = data.get("notebook_path") if event["tool_name"]=="NotebookEdit" else data["file_path"]
    ensure(name and Path(name).is_absolute(), "require absolute file path")
    absolute = Path(name)
    ensure(not absolute.is_symlink(), "refuse linked destination")
    path = absolute.resolve().relative_to(Path.cwd())
    ensure(path.parts and path.parts[0].casefold() not in (".git",".compass")
           and not kind(str(path)) and str(path).casefold() not in {n.casefold() for n in body["protected"]},
           f"{path}:1 protected path")


def hook(reviewed):
    argv = [sys.executable,"-I","-B","-S",str(Path(__file__).resolve()),"guard","--reviewed",reviewed]
    cmd = "cd "+shlex.quote(str(Path.cwd()))+" && "+shlex.join(argv)+" || exit 2"
    return {"hooks":{"PreToolUse":[{"matcher":"^(Edit|Write|MultiEdit|NotebookEdit|Bash)$",
                    "hooks":[{"type":"command","command":cmd}]}]}}


def execute(argv, body):
    """Owner check on candidate code, inside the candidate sandbox. A timeout is a failure."""
    if argv[:2] == ["node", "--compass-count"]:
        expected = int(argv[2])
        result = added.run(argv[3], hidden(body), timeout=90)
        if result.get("infra"):
            raise Infra(result["error"])
        ok = ("error" not in result and len(result["cases"]) == expected
              and (result.get("summary") or {}).get("passed") == expected)
        observed = (result.get("summary") or {}).get("passed", 0)
        diagnostic = f"Expected {expected} passing cases, observed {observed}. " + result.get("error", "")
        return int(not ok), result["location"], diagnostic
    with tempfile.TemporaryDirectory(prefix="compass-check-") as tmp:
        env = {**SAFE, **added.confined_env(tmp), "npm_config_offline":"true","npm_config_audit":"false",
               "npm_config_fund":"false","GOPROXY":"off","GOTOOLCHAIN":"local","CARGO_NET_OFFLINE":"true",
               "PYTHONDONTWRITEBYTECODE":"1"}
        try:
            proc = subprocess.run(added.sandboxed(argv, hidden(body), tmp, tools=(argv[0], "node")),
                                  env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, timeout=90)
        except subprocess.TimeoutExpired:
            return "timeout", None, "timed out after 90 seconds"
    if proc.returncode == 71 and b"sandbox_apply" in proc.stdout:
        raise Infra("candidate sandbox unavailable (nested sandbox?)")
    output = proc.stdout.decode(errors="replace").replace(str(Path.cwd())+"/","")
    match = re.search(r'([\w./-]+\.[a-zA-Z]+:\d+)', output)
    if not match:
        output = re.sub(r'File "([^"]+)", line (\d+)', r'\1:\2', output)
        match = re.search(r'([\w./-]+\.py:\d+)', output)
    return proc.returncode, match.group(1) if match else None, output[-1500:]


def ledger_root():
    """Owner sets the ledger at plan time; the reviewed digest pins it, so check ignores the env."""
    value = os.environ.get("COMPASS_LEDGER")
    ensure(value != "", "COMPASS_LEDGER is empty: unset it or name an absolute owner directory")
    root = Path(value) if value else Path.home()/".local/state/repo-compass"
    ensure(root.is_absolute(), "COMPASS_LEDGER must be absolute")
    root = root.resolve()
    temps = {Path(t).resolve() for t in (*TEMP, tempfile.gettempdir(), os.environ.get("TMPDIR") or "/tmp")}
    ensure(not root.is_relative_to(Path.cwd().resolve()), "repair ledger must live outside the clone")
    ensure(not any(root.is_relative_to(t) for t in temps), "repair ledger must not be in a temporary directory")
    return str(root)


def hide(paths):
    """Owner paths candidate code must not read, e.g. receipts and the oracle folder."""
    ensure(all(Path(p).is_absolute() for p in paths), "--hide needs absolute paths")
    return sorted({str(Path(p).resolve()) for p in paths})


def hidden(body):
    return [body["ledger"], *body.get("hidden", [])]


def slot(body, reviewed):
    ensure(body.get("ledger"), "plan has no pinned repair ledger: plan again")
    return Path(body["ledger"])/("retry-"+digest([str(Path.cwd().resolve()), reviewed]))


def ticket(token, body, reviewed):
    """Validate only. The spent marker is written after a real verdict."""
    ensure(re.fullmatch("[0-9a-f]{64}",token), "invalid retry token")
    path = slot(body, reviewed)
    try:
        data = json.loads(content(path))
        stored = data.pop("token")
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        raise Infra(f"repair ledger unreadable: {type(exc).__name__}")
    ensure(stored==token==digest(data) and data["reviewed"]==reviewed, "retry mismatch")
    ensure(not path.with_suffix(".spent").exists(), "retry already spent")
    return path, data


def redact(text):
    """Feedback reaches the writer: no owner paths."""
    text = str(text)
    for path, label in ((Path.cwd().resolve(), "."), (HERE.parent, "<compass>"),
                        (Path(sys.executable), "python3"), (Path.home(), "~")):
        for form in (path.as_uri(), str(path)):
            text = text.replace(form, label)
    return re.sub(r"(?:file://)?/(?:Users|home|private|var|tmp)/[^\s'\"]*", "<path>", text)


def gate(args):
    record = dict(kind="workspace.run/2",model=args.model,repairs=args.repairs,base=head(),
                  reviewed=args.reviewed,checks=[],decision="BLOCK",time_ns=time.time_ns())
    outcomes = record["outcomes"] = {
        f"L{i}": dict(status="skipped", reason="Stopped before layer") for i in range(9)}
    def mark(layer, status, reason):
        result = dict(status=status, reason=reason)
        if layer == "auxiliary":
            record["auxiliary"] = result
        else:
            outcomes[layer] = result

    mark("L0", "skipped", "Owner judges intent")
    mark("L7", "skipped", "Owner judges proposals")
    stage = "L8"
    frozen = used = None
    tests = {}
    argv = []
    try:
        body = approved(args.reviewed)
        if args.retry is not None:
            used, data = ticket(args.retry, body, args.reviewed)
            frozen = data["tests"]
        if not any(level == "L2" for level,_ in body["checks"]):
            mark("L2", "deferred", NO_STATIC)
        for layer in ("L4","L5"):
            if not any(k == layer for k,_ in body["checks"]):
                mark(layer, "skipped", "No declared command")
        record.update(arm=body["arm"], layers=body["layers"])
        before = changes(body)
        tests = {n:fingerprint(n) for n in added.files()}
        ensure(frozen is None or frozen == tests, "frozen added tests changed during repair")
        mark("L1", "pass", "Protected inventory verified")
        mark("L8", "pass", "Approval, base and diff verified, hook not assessed")
        record.update(paths=sorted(before),candidate=digest([body["base"],before]))
        if not any(k == "L3" for k,_ in body["checks"]):
            mark("L3", "skipped", "No reviewed test")
        ensure(any(k == "L3" for k,_ in body["checks"]), "no reviewed check, supply --test at plan time")
        pending = True
        for layer,argv in body["checks"]:
            stage = layer
            if layer == "L3" and pending:
                pending = False
                record["added"] = results = []
                if not tests:
                    argv = []
                    reason = f"no added test in {added.ZONE}; add at least one case-*.mjs"
                    mark("L3","fail",reason)
                    record["failure"] = failure("L3","no added test",f"{added.ZONE}:1","case-*.mjs",
                                                reason,"Add a reviewed test, then rerun.")
                    break
                for name in tests:
                    results.append(added.run(name, hidden(body)))
                    stage = "L8"
                    ensure(changes(approved(args.reviewed)) == before, "candidate changed during tests")
                    stage = "L3"
                failed = next((x for x in results if "error" in x),None)
                if failed:
                    argv = failed["argv"]
                    if failed.get("infra"):
                        raise Infra(failed["path"]+": "+failed["error"])
                    mark("L3","fail",failed["error"])
                    record["failure"] = failure("L3","added test",failed["location"],"pass",
                                                failed["error"],"Repair source only and rerun.")
                    break
            rc,loc,out = execute(argv, body)
            mark(layer, "fail" if rc else "pass", "Check exit "+str(rc))
            stage = "L8"
            record["checks"].append(dict(layer=layer,argv=argv,exit=rc))
            ensure(changes(approved(args.reviewed)) == before, "candidate changed during checks")
            if rc:
                where = loc or next(iter(before),".compass/intent.md")+":1"
                record["failure"] = failure(layer,"reviewed check",where,0,rc,
                                            "Inspect this check and repair the smallest failing change.")
                record["diagnostic"] = out
                print(f"{where} check exit {rc}\n{out}",file=sys.stderr)
                break
        else:
            record["decision"]="ACCEPT"
    except (ValueError,OSError,subprocess.SubprocessError) as exc:
        if isinstance(exc, (Infra, subprocess.TimeoutExpired)):
            record["infra"] = str(exc)
            record["decision"] = "BLOCK"
        record["error"]=str(exc)
        mark(stage, "fail", str(exc))
        record["failure"] = failure(stage, "workspace check", str(exc), "valid", "blocked",
                                    "Review protected paths and approval before rerunning.")
    if used is not None and "infra" not in record:
        try:
            used.with_suffix(".spent").open("x").close()
            record.update(previous=data["previous"],repairs=1)
        except FileExistsError:
            record.update(decision="BLOCK",error="retry already spent")
            record["failure"] = failure("L8","workspace check","retry already spent","valid","blocked",
                                        "Start a new submission.")
        except OSError as exc:
            record.update(decision="BLOCK",infra=f"cannot mark retry spent: {exc.strerror}")
            record["failure"] = failure("L8","workspace check",record["infra"],"valid","blocked",
                                        "Owner: run check outside the writer sandbox.")
    if record["decision"] == "BLOCK":
        f = record["failure"]
        loc = re.search(r"([^\n]+?:[0-9]+)",f["input"])
        record["feedback"] = {k: redact(v) for k, v in dict(
            layer=f["check"],location=loc[1] if loc else ".compass/plan.json:1",
            reason=record.get("error") or record.get("diagnostic") or str(f["actual"]),
            reproduce=shlex.join(argv) if f["check"]!="L8" and argv else
            shlex.join([sys.executable,"-IBS",str(Path(__file__).resolve()),"check",
                        "--reviewed",args.reviewed,"--model",args.model])).items()}
        if (record.get("arm")=="E" and args.retry is None and not args.repairs and f["check"]!="L8"
                and "infra" not in record and f["rule"]!="no added test"):
            data = dict(previous=record["time_ns"],reviewed=args.reviewed,tests=tests)
            token = digest(data)
            try:
                path = slot(body, args.reviewed)
                path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                with path.open("x") as stream:
                    json.dump(dict(data,token=token),stream)
                record["retry"] = token
            except FileExistsError:
                record["retry_denied"] = "repair already issued for this submission"
            except (ValueError, OSError) as exc:
                record["retry_denied"] = str(exc)
    mark("L6", "pass", "Single retry available" if "retry" in record else "Recorded final decision")
    logs = LOCAL/"runs"
    ensure(not LOCAL.is_symlink() and not logs.is_symlink() and logs.is_dir(),"invalid run directory")
    with (logs/f'{record["time_ns"]}.json').open("x") as stream:
        json.dump(record,stream,indent=2)
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument("action",choices=["plan","apply","check","hook","guard","coach"])
    parser.add_argument("--arm",choices=ARMS,default="E")
    parser.add_argument("--protect",action="append",default=[])
    parser.add_argument("--hide",action="append",default=[])
    parser.add_argument("--init",action="store_true")
    parser.add_argument("--intent")
    parser.add_argument("--scope")
    parser.add_argument("--acceptance")
    parser.add_argument("--formal")
    parser.add_argument("--runtime")
    parser.add_argument("--test",action="append")
    parser.add_argument("--static",action="append")
    parser.add_argument("--reviewed")
    parser.add_argument("--model")
    parser.add_argument("--retry")
    parser.add_argument("--repairs",type=int,default=0)
    args = parser.parse_args()
    ensure(Path(".git").is_dir() and not Path(".git").is_symlink() and
           git("rev-parse","--show-toplevel").decode().strip()==str(Path.cwd()),"ordinary clone root required")
    if args.action in ("plan","apply"):
        body = plan(args)
        if args.action=="plan":
            print(body["files"]["layers.md"], file=sys.stderr, end="")
            return {"preview":body,"digest":digest(body)}
        install(body,args.reviewed)
        return {"installed":args.reviewed,"base":body["base"]}
    ensure(args.reviewed,"supply the owner's digest")
    if args.action=="check":
        ensure(not (args.retry and args.repairs), "use retry or legacy repair annotation separately")
        ensure(args.model and args.repairs>=0,"supply --model and a nonnegative repair count")
        return gate(args)
    body=approved(args.reviewed)
    if args.action=="hook":
        return hook(args.reviewed)
    if args.action=="guard":
        guard(body,json.load(sys.stdin))
        return None
    layers=body["layers"]
    response={"instruction":body["files"]["rules.local.md"]}
    if layers["static_gate"]:
        changes(body)
        for level,argv in body["checks"]:
            if level not in ("auxiliary","L2"):
                continue
            rc,loc,out=execute(argv, body)
            if rc:
                response["decision"]="BLOCK"
                if layers["structured_feedback"]:
                    response["failure"]=failure(level,"whitespace check" if level == "auxiliary" else "static check",loc or ".compass/intent.md:1",
                                               0,rc,"Correct the reported issue and rerun. "+out)
                return response
        response["decision"]="PASS"
    return response


if __name__=="__main__":
    try:
        result=main()
    except (OSError,ValueError,KeyError,TypeError,RuntimeError,subprocess.SubprocessError) as exc:
        print(f"BLOCK {exc}",file=sys.stderr)
        result={"decision":"BLOCK","error":str(exc)}
    if result is not None:
        print(json.dumps(result,indent=2))
        sys.exit(2 if result.get("decision")=="BLOCK" else 0)
