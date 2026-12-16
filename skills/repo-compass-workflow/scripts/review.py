"""Optional reviewer primitives. No target imports, subprocesses or writes."""
import hashlib
import json
import os
import stat
import sys
from contextlib import ExitStack
from pathlib import Path


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False).encode()).hexdigest()


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def read_selected(root, names):
    """Read an operator-selected list in a stationary local POSIX snapshot."""
    require(0 < len(names) <= 12 and len(set(names)) == len(names), "file count")
    result = {}
    remaining = 131072
    directory = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    with ExitStack() as stack:
        path = Path(root).absolute()
        require(".." not in path.parts, "root traversal")
        fd = os.open("/", directory)
        stack.callback(os.close, fd)
        for part in path.parts[1:]:
            fd = os.open(part, directory, dir_fd=fd)
            stack.callback(os.close, fd)
        for name in names:
            parts = name.split("/")
            require(len(parts) <= 5 and all(p and p not in (".", "..") and
                    p.isprintable() and not p.startswith(".") or
                    (p == ".github" and i == 0 and name.startswith(".github/workflows/"))
                    for i, p in enumerate(parts)), "unsupported path")
            with ExitStack() as sub:
                parent = fd
                for part in parts[:-1]:
                    parent = os.open(part, directory, dir_fd=parent)
                    sub.callback(os.close, parent)
                    try:
                        os.stat(".git", dir_fd=parent, follow_symlinks=False)
                    except FileNotFoundError:
                        pass
                    else:
                        raise ValueError("nested repository")
                meta = os.stat(parts[-1], dir_fd=parent, follow_symlinks=False)
                require(stat.S_ISREG(meta.st_mode) and meta.st_nlink == 1, "unsafe file")
                limit = min(32768, remaining)
                require(meta.st_size <= limit, f"{name}: {meta.st_size} bytes exceeds {limit}")
                leaf = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                               dir_fd=parent)
                with os.fdopen(leaf, "rb", buffering=0) as f:
                    require(os.path.samestat(meta, os.fstat(leaf)), "file replaced")
                    data = f.read(meta.st_size)
                    after = os.fstat(leaf)
                require(len(data) == meta.st_size == after.st_size and
                        after.st_mtime_ns == meta.st_mtime_ns and after.st_nlink == 1,
                        "snapshot drift")
                require(b"\0" not in data, "binary")
                result[name] = data.decode("utf8")
                remaining -= len(data)
    return result


def preview(spec, files):
    require(set(spec) == set("mode owner author files intent observations hooks unknown rule counterexample acceptance checks recovery".split()), "unexpected card fields")
    mode = spec["mode"]
    require(mode in ("adopt", "init"), "bad mode")
    require(set(spec["files"]) == set(files), "inventory mismatch")
    require(bool(files) == (mode == "adopt") and bool(spec["observations"]) == bool(files),
            "wrong mode")
    for key in ("owner", "author", "intent", "acceptance", "rule", "counterexample", "recovery"):
        require(isinstance(spec[key], str) and spec[key].strip(), key)
    require(isinstance(spec["hooks"], dict) and set(spec["hooks"]) == {"CI", "lint", "tests"},
            "inventory hooks")
    require(isinstance(spec["files"], list) and len(spec["files"]) == len(files), "file list")
    require(isinstance(spec["unknown"], list) and isinstance(spec["checks"], list), "list expected")
    require(spec["author"] != spec["owner"], "separate author and reviewer")
    checks = spec["checks"]
    require(checks and all(isinstance(c, str) and c.strip() for c in checks)
            and len(set(checks)) == len(checks), "missing or duplicate gates")
    evidence = []
    for name, start, end, claim in spec["observations"]:
        lines = files[name].splitlines()
        require(1 <= start <= end <= len(lines), "citation out of range")
        evidence.append({"citation": f"{name}:{start}-{end}", "review_claim": claim,
                         "span_digest": digest(lines[start-1:end])})
    starter = {}
    if mode == "init":
        starter = {
            "SPEC.md": {k: spec[k] for k in ("intent", "acceptance", "counterexample", "unknown")},
            "REVIEW.json": {"proposed": checks, "owner": spec["owner"], "trusted_runner": None,
                            "rule": spec["rule"], "approved": False,
                            "protected": ["tests", "CI", "policy", "oracle", "verifier"]},
            "HANDOFF.md": {"feedback": "gate / failing input / expected / observed / smallest repair",
                           "decision": "pending", "recovery": spec["recovery"]}}
    return {"mode": mode, "preview_only": starter, "snapshot": digest(files), "bytes": sum(len(t.encode()) for t in files.values()),
            "evidence": evidence, "plan": spec, "plan_digest": digest(spec),
            "decision": "pending owner review", "baseline": "not run",
            "checks": {c: "proposed" for c in checks}}


def policy(packet, editable, oracle, verifier):
    """Construct a review target. Only an independently retained copy is authoritative."""
    spec = packet["plan"]
    require(digest(spec) == packet["plan_digest"], "changed proposal")
    require(oracle and verifier and editable, "missing control identity")
    return {"snapshot": packet["snapshot"], "plan": packet["plan_digest"],
            "editable": editable, "oracle": oracle, "verifier": verifier,
            "checks": list(spec["checks"]), "author": spec["author"], "owner": spec["owner"]}


def decide(base, current, candidate, approval, receipt):
    """Caller supplies a trusted base, complete change map and independent receipts."""
    if base != current:
        return "BLOCK stale base or changed controls"
    if set(candidate) != {base["editable"]}:
        return "BLOCK separate owner review for protected or unknown paths"
    if not approval or approval.get("policy") != digest(base) or not (
            approval.get("reviewer") == base["owner"] != base["author"]
            and approval.get("approved") is True):
        return "BLOCK unapproved policy"
    if not receipt or receipt.get("binding") != digest([base, candidate]):
        return "BLOCK stale or missing candidate receipt"
    if receipt.get("oracle") != base["oracle"] or receipt.get("policy") != digest(base):
        return "BLOCK stale verifier"
    gates = base["checks"]
    if not gates or receipt.get("results") != {key: "pass" for key in gates}:
        return "BLOCK gate failure or incomplete checks"
    if receipt.get("independent") is not True:
        return "BLOCK independent acceptance"
    return "ACCEPT"


def unique(pairs):
    require(len(dict(pairs)) == len(pairs), "duplicate card key")
    return dict(pairs)


if __name__ == "__main__":
    # The operator supplies the root and paths independently of the review card.
    try:
        raw = sys.stdin.buffer.read(16385)
        require(len(raw) <= 16384, "oversized card")
        card = json.loads(raw, object_pairs_hook=unique)
        files = read_selected(sys.argv[1], sys.argv[2:]) if len(sys.argv) > 1 else {}
        print(json.dumps(preview(card, files), indent=2))
    except (ValueError, OSError, KeyError, TypeError) as exc:
        sys.exit(f"BLOCK preview: {exc}")
