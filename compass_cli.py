"""Install the opt-in Compass skill and dispatch reviewed owner commands."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
VERSION = json.loads((ROOT / "package.json").read_text())["version"]
HOSTS = {"codex": ".agents", "claude": ".claude"}
MARKER = ".repo-compass.json"
WORKSPACE = ROOT / "setup/workspace.py"


def payload(host):
    src = ROOT / "skills/repo-compass"
    text = (src / "SKILL.md").read_text()
    files = {}
    if host == "claude":
        text = text.replace("---\n", "---\ndisable-model-invocation: true\n", 1)
    else:
        files["agents/openai.yaml"] = (src / "agents/openai.yaml").read_bytes()
    files["SKILL.md"] = text.encode()
    return files


def hashes(files):
    return {name: hashlib.sha256(data).hexdigest() for name, data in files.items()}


def inspect_install(path, host):
    for parent in (path.parent.parent, path.parent, path):
        if parent.is_symlink() or (parent.exists() and not parent.is_dir()):
            raise ValueError(f"Refusing linked or non-directory path: {parent}")
    if not path.exists():
        return None
    files = {}
    for p in path.rglob("*"):
        name = p.relative_to(path).as_posix()
        if p.is_symlink() or (p.is_dir() and (name != "agents" or host != "codex")):
            raise ValueError(f"Unexpected entry: {p}")
        if p.is_dir():
            continue
        if not p.is_file() or p.stat().st_nlink != 1:
            raise ValueError(f"Unexpected file: {p}")
        files[name] = p.read_bytes()
    if MARKER not in files:
        raise ValueError(f"Existing skill is not managed by Repo Compass: {path}")
    info = json.loads(files.pop(MARKER))
    if (not isinstance(info, dict) or info.get("host") != host or
            info.get("files") != hashes(files) or set(files) != set(payload(host))):
        raise ValueError(f"Modified or incomplete skill, review manually: {path}")
    return info


def manage(action, args):
    parser = argparse.ArgumentParser(prog="repo-compass " + action)
    parser.add_argument("--host", choices=[*HOSTS, "both"])
    parser.add_argument("--project", type=Path, help="Project root instead of your home")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--from-compass", action="store_true",
                        help="Update an unmodified legacy compass skill to repo-compass")
    opt = parser.parse_args(args)
    if opt.from_compass and action != "update":
        parser.error("--from-compass requires update")
    if not opt.host:
        if not sys.stdin.isatty():
            parser.error("specify --host codex, claude or both")
        opt.host = input("Host (codex/claude/both): ").strip().lower()
        if opt.host not in (*HOSTS, "both"):
            parser.error("unknown host")
        if opt.project is None:
            choice = input("Scope (personal/project in current directory) [personal]: ").strip().lower()
            if choice == "project":
                opt.project = Path.cwd()
            elif choice not in ("", "personal"):
                parser.error("unknown scope")
    root = (opt.project or Path.home()).absolute()
    if root.is_symlink() or not root.is_dir():
        parser.error("choose an existing, non-linked root")
    root = root.resolve()
    plans = []
    for host in HOSTS if opt.host == "both" else [opt.host]:
        dst = root / HOSTS[host] / "skills/repo-compass"
        source = dst
        if opt.from_compass:
            if dst.exists() or dst.is_symlink():
                raise ValueError(f"Migration destination already exists: {dst}")
            source = dst.with_name("compass")
        old = inspect_install(source, host)
        files = payload(host)
        meta = dict(host=host, version=VERSION, files=hashes(files))
        if action == "install" and old and old != meta:
            raise ValueError(f"Use update to replace the managed version at {dst}")
        if action == "update" and not old:
            raise ValueError(f"No managed skill at {source}")
        if (action == "uninstall" and not old) or (source == dst and action != "uninstall" and old == meta):
            print("Unchanged:", dst)
            continue
        files[MARKER] = (json.dumps(meta, sort_keys=True, indent=2)+"\n").encode()
        plans.append((source, dst, files, old))
    for source, dst, files, old in plans:
        if source != dst:
            print("Migrating from", source)
        print("Preview" if opt.dry_run else "Applying", action, dst)
        if opt.dry_run:
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=dst.parent, prefix=".compass-") as work:
            stage, backup = Path(work)/"new", Path(work)/"previous"
            if action != "uninstall":
                for name, data in files.items():
                    target = stage/name
                    target.parent.mkdir(exist_ok=True, parents=True)
                    target.write_bytes(data)
            if old:
                source.rename(backup)
            try:
                if action != "uninstall":
                    stage.rename(dst)
            except BaseException:
                if old:
                    backup.rename(source)
                raise
    if plans and not opt.dry_run:
        print("Open a new session. Host settings and hooks were left unchanged.")


def doctor():
    git = shutil.which("git")
    checks = {
        "git_no_lazy_fetch": bool(git and subprocess.run(
            [git, "--no-lazy-fetch", "--version"], capture_output=True).returncode == 0),
        "node": shutil.which("node"),
        "macos_sandbox": sys.platform == "darwin" and os.access("/usr/bin/sandbox-exec", os.X_OK),
        "ordinary_clone_root": Path(".git").is_dir() and not Path(".git").is_symlink(),
        "workspace_present": Path(".compass/plan.json").is_file(),
    }
    print(json.dumps(dict(version=VERSION, python=sys.version.split()[0], checks=checks,
                          note="Presence only. No repository checks or hook installation."), indent=2))


def main():
    if sys.version_info < (3, 11):
        raise ValueError("Python 3.11+ required")
    args = sys.argv[1:]
    action = args.pop(0) if args else "--help"
    if action in ("install", "update", "uninstall"):
        return manage(action, args)
    if action == "doctor" and not args:
        return doctor()
    if action in ("--version", "-V"):
        print(VERSION)
        return
    if action in ("-h", "--help"):
        print("""Repo Compass · local alpha
  install | update | uninstall [--host codex|claude|both] [--project DIR] [--dry-run]
  update --from-compass               Migrate a managed legacy skill
  doctor                              Show prerequisites without running project checks
  adopt | init                        Preview a plan in a clean clone
  apply [--init] --reviewed DIGEST    Apply the reviewed plan with identical options
  check --reviewed DIGEST --model ID  Run the approved checks with writers stopped
  hook --reviewed DIGEST              Print optional Claude Code configuration
Use $repo-compass audit or /repo-compass audit in chat. Read RELEASE.md for limits.""")
        return
    if action not in ("adopt", "init", "apply", "check", "hook"):
        raise ValueError("Unknown command. Use repo-compass --help")
    if action in ("adopt", "init"):
        if "--init" in args:
            raise ValueError("Choose either adopt or init")
        args = (["--init"] if action == "init" else []) + args
        action = "plan"
    os.execv(sys.executable, [sys.executable, "-IBS", str(WORKSPACE), action, *args])


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as exc:
        sys.exit(f"Repo Compass: {exc}")
