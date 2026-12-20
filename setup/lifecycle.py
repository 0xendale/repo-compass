"""Owner-side operations. Only reviewed recipe code executes, never a target hook."""
import difflib
import hashlib
import json
import os
import platform
import stat
import tempfile
from pathlib import Path


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def ensure(condition, message):
    if not condition:
        raise ValueError(message)


def create(root, files):
    root.mkdir(mode=0o700)
    for name, text in files.items():
        ensure(not Path(name).is_absolute() and ".." not in Path(name).parts, "invalid path")
        path = root/name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("x", encoding="utf8", newline="") as stream:
            stream.write(text)


def inventory(root, expected, edit):
    """Closed manifest in an operator-controlled quiescent directory. No ignored paths."""
    seen = {}
    parents = {str(p) for name in expected for p in Path(name).parents}
    def visit(folder):
        for path in folder.iterdir():
            name = path.relative_to(root).as_posix()
            meta = path.lstat()
            if stat.S_ISDIR(meta.st_mode):
                ensure(name in parents, "unexpected directory")
                visit(path)
                continue
            ensure(name in expected and stat.S_ISREG(meta.st_mode) and meta.st_nlink == 1
                   and not (meta.st_mode & 0o111), "unexpected file, link or executable")
            ensure(meta.st_size <= 32768, "oversized input")
            with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb") as f:
                data = f.read(32769)
            ensure(len(data) == meta.st_size, "changed size")
            seen[name] = data.decode()
            ensure(name == edit or seen[name] == expected[name], f"protected: {name}")
    ensure(stat.S_ISDIR(root.lstat().st_mode), "missing or linked setup")
    visit(root)
    ensure(seen.keys() == expected.keys(), "missing setup file")
    return seen


def failure(check, rule, case, expected, actual, repair):
    return dict(check=check, rule=rule, input=case, expected=expected, actual=actual, repair=repair)


class Session:
    """Trusted recipe + approved plan live outside the writable candidate copy."""
    def __init__(self, recipe, root):
        self.recipe, self.root = recipe, root.absolute()
        ensure(self.root.parent.resolve() == self.root.parent and self.root.name not in ("", ".", ".."),
               "use a real, existing parent")
        self.base = recipe.base()
        changes = recipe.changes(self.base)
        ensure(all(name and not Path(name).is_absolute() and
                   all(p not in ("", ".", "..", ".git") for p in name.split("/"))
                   for name in set(self.base) | set(changes)), "invalid path")
        self.files = {**self.base, **changes}
        ensure(recipe.edit in self.files and recipe.required, "missing editable path or checks")
        self.controls = recipe.controls()
        self.approved = None

    def plan(self):
        diff = {}
        for path, text in self.files.items():
            if self.base.get(path) != text:
                diff[path] = "".join(difflib.unified_diff(
                    self.base.get(path, "").splitlines(True), text.splitlines(True),
                    fromfile="a/"+path if path in self.base else "/dev/null", tofile="b/"+path))
        body = dict(version=1, mode=self.recipe.mode, destination=self.root.name,
                    revision=self.recipe.revision, base=digest(self.base), setup=digest(self.files),
                    controls=self.controls, editable=self.recipe.edit,
                    environment=platform.python_implementation()+" "+platform.python_version(),
                    decision=self.recipe.intent, required=list(self.recipe.required), changes=diff)
        return {**body, "digest": digest(body)}

    def apply(self, reviewed):
        plan = self.plan()
        ensure(reviewed == plan["digest"], "preview mismatch")
        ensure(self.recipe.controls() == self.controls, "control drift")
        create(self.root, self.files)
        inventory(self.root, self.files, self.recipe.edit)
        self.approved = reviewed

    def check(self, previous=None):
        plan = self.plan()
        receipt = dict(kind="compass.check/1", mode=plan["mode"], revision=plan["revision"],
                       plan=plan["digest"], controls=self.controls, environment=plan["environment"],
                       candidate=None, decision="BLOCK", checks={}, feedback=[])
        try:
            ensure(self.approved == plan["digest"], "no matching owner plan")
            ensure(self.recipe.controls() == self.controls, "verifier changed")
            candidate = inventory(self.root, self.files, self.recipe.edit)
            receipt["candidate"] = digest(candidate)
            receipt["patch"] = "".join(difflib.unified_diff(
                self.files[self.recipe.edit].splitlines(True), candidate[self.recipe.edit].splitlines(True),
                fromfile="setup/"+self.recipe.edit, tofile="candidate/"+self.recipe.edit))
            if previous is not None:
                ensure(all(previous.get(k) == receipt[k] for k in receipt if k not in ("decision", "checks", "feedback")), "stale scope or candidate")
            with tempfile.TemporaryDirectory(dir=self.root.parent) as tmp:
                checks, errors = self.recipe.verify(candidate, Path(tmp)/"verification")
            receipt.update(checks=checks, feedback=errors)
            if errors:
                receipt["decision"] = "REJECT"
            else:
                ensure(set(checks) == set(self.recipe.required)
                       and all(x["status"] == "pass" for x in checks.values()), "missing or skipped check")
                ensure(candidate == inventory(self.root, self.files, self.recipe.edit), "candidate drift")
                ensure(self.recipe.controls() == self.controls, "control drift")
                receipt["decision"] = "PASS"
            if previous is not None:
                ensure(receipt == previous, "receipt disagrees with fresh verification")
        except (OSError, ValueError, KeyError, TimeoutError) as error:
            receipt.update(decision="BLOCK", feedback=[failure("scope", "reviewed setup required",
                           self.recipe.edit, "matching plan, tree and checks", str(error),
                           "Restore the approved copy or request separate review and rerun.")])
        return receipt
