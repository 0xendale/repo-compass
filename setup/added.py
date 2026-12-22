"""Owner-reviewed Node test zone. No target scripts are loaded by Python."""
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import tempfile

ZONE = Path("scripts/added")
REPORT = Path(__file__).with_name("report.mjs").resolve()
SANDBOX = "/usr/bin/sandbox-exec"
COMMAND = ["node", "--test", "--test-reporter="+REPORT.as_uri()]


def toolchain(*names):
    """Install prefixes of the named tools, e.g. a Node under ~/.nvm, which stay readable."""
    roots = set()
    for name in names:
        found = shutil.which(name)
        if found:
            roots.add(Path(os.path.realpath(found)).parents[1])
    return roots


def policy(hidden, tmp, files=(), tools=("node",), cwd=None):
    """Candidate code runs here: no network, writes only to tmp, home and owner paths unreadable."""
    def rule(action, paths, extra=""):
        paths = " ".join(f"(subpath {json.dumps(str(Path(p).resolve()))})" for p in paths)
        return f"({action} {paths}{extra})" if paths or extra else ""
    cwd = Path(cwd or Path.cwd()).resolve()
    hidden = [Path(h).resolve() for h in hidden]
    literals = "".join(f" (literal {json.dumps(str(Path(f).resolve()))})" for f in (REPORT, *files))
    return "\n".join(filter(None, [
        "(version 1)", "(allow default)", "(deny network*)", "(deny file-write*)",
        rule("allow file-write*", [tmp], ' (subpath "/dev")'),
        rule("deny file-read*", [Path.home(), *hidden]),
        "(allow file-read-metadata)",
        rule("allow file-read*", [cwd, tmp, *toolchain(*tools)], literals),
        rule("deny file-read* file-write*", [h for h in hidden if not cwd.is_relative_to(h)]),
        rule("allow file-read*", [], "".join(f" (literal {json.dumps(str(Path(f).resolve()))})" for f in files))]))


def sandboxed(argv, hidden, tmp, files=(), tools=("node",), cwd=None):
    return [SANDBOX, "-p", policy(hidden, tmp, files, tools, cwd), *argv]


def confined_env(tmp):
    return {"PATH": os.environ["PATH"], "HOME": tmp, "TMPDIR": tmp, "npm_config_cache": tmp+"/npm"}


def bounded(argv, timeout, **options):
    """Run candidate code. Stop its whole process group on timeout: node --test keeps tests in children."""
    with subprocess.Popen(argv, stdin=subprocess.DEVNULL, start_new_session=True, **options) as proc:
        try:
            out, err = proc.communicate(timeout=timeout)
        except BaseException:
            os.killpg(proc.pid, signal.SIGKILL)
            raise
    return subprocess.CompletedProcess(argv, proc.returncode, out, err)


def files():
    for path in (ZONE.parent, ZONE):
        if path.is_symlink() or (path.exists() and not path.is_dir()):
            raise ValueError(f"{path}:1 unsafe test directory")
    if not ZONE.exists():
        return []
    result = []
    for path in ZONE.iterdir():
        if len(result) >= 32 or not re.fullmatch(r"case-[a-z0-9-]+\.mjs", path.name):
            raise ValueError(f"{path}:1 unexpected test path or too many files")
        if path.is_symlink() or not path.is_file() or path.stat().st_nlink != 1:
            raise ValueError(f"{path}:1 unsafe added test")
        result.append(str(path))
    return sorted(result)


def run(name, hidden, files=(), timeout=12, cwd=None):
    argv = [*COMMAND,name]
    result = dict(path=name,argv=argv,exit=None,location=name+":1",cases=[])
    try:
        with tempfile.TemporaryDirectory(prefix="compass-check-") as tmp:
            proc = bounded(sandboxed(argv, hidden, tmp, files, cwd=cwd), timeout, env=confined_env(tmp), cwd=cwd,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        result.update(exit=proc.returncode,stderr=proc.stderr[-1500:].decode(errors="replace"))
        if not proc.stdout:
            raise ValueError(result["stderr"] or "missing test report")
        report = json.loads(proc.stdout)
        result.update(report)
        bad = next((c for c in report["cases"] if c["status"] != "pass"), None)
        if bad:
            result["location"] = f"{name}:{bad['line']}"
            raise ValueError(bad["name"]+": "+(bad["error"] or bad["status"]))
        if proc.returncode or not (report["summary"] or {}).get("passed"):
            raise ValueError("no executed tests or unsuccessful runner")
    except (ValueError, OSError, subprocess.SubprocessError, KeyError, TypeError) as exc:
        result["error"] = str(exc)[:1500]
        # No verdict: the runner could not start or was sandboxed twice. A timeout is the
        # candidate's failure, not infrastructure.
        if isinstance(exc, OSError) or "sandbox_apply" in result.get("stderr", ""):
            result["infra"] = True
    return result
