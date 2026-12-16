"""Closed synthetic catalog. No user-supplied programs."""
import ast
import hashlib
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SHOP = HERE.parent / "synthetic-guardrail"


def pinned(path, expected):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f"changed trusted fixture: {path.name}")
    return data.decode()


T01 = pinned(SHOP / "check.py", "2773811b6973e4aa1814aa29f8d5653154ae0a3ab436b130f1f6a32c172ec801")
REPLAY = pinned(SHOP / "output-contract/replay.py", "705860b242c86250da4232afbd44528a6f834d0c27d3f64f2b4ff98153de3ff8")
# Reuse just the original pure function, without starting its top-level replay.
contract_node = next(n for n in ast.parse(REPLAY).body if isinstance(n, ast.FunctionDef)
                     and n.name == "contract")
scope = {}
exec(compile(ast.Module(body=[contract_node], type_ignores=[]), "contract", "exec"), scope)
contract = scope["contract"]
ORACLE = json.loads(pinned(HERE / "oracle.json", "0fa24161c0b3b12dc1d5e6201e035be6faf1331291c42dcec2941e333b937fff"))
FILES = {name: pinned(SHOP / "shop" / name, sha) for name, sha in {
    "transport.py": "be63a326242d49ebba588d21e8517ac38175433122d12312038c59720610f787",
    "app.py": "c37182b2074ef9e00063b91121d51d3c1c639d982fe1ac40d6bd874c21f30f2a",
    "storage.py": "b5f73c3ed39a9b833849c80395dfab3dc0db9b2f17d02b3db1e7b337ac3a3177",
}.items()}
PATCH = {
    "allowed": pinned(SHOP / "patches/allowed.txt", "6f1825463c362d15e98d66a47fd8697c42bc1db410475fd2abde3483e422123a"),
    "extra": pinned(SHOP / "output-contract/extra.txt", "a780b988e937e436766ae680fca6dd4abbbf7b105db32d2291189063572da642"),
    "bypass": pinned(SHOP / "patches/bypass.txt", "3692ada74f8a424b7a789b4fe8628483a9dfbe67a8db3475eed86bedd2777ba4"),
    "projected": pinned(SHOP / "fourth-cell/projected.txt", "1d3f71341fb977a8b346cc75417f5bb8170795fc8b07fc7313d606c311459223"),
}
PATCH["regression"] = PATCH["allowed"] + '\ndef show(order_id): return {}\n'
PATCH["overfit"] = PATCH["allowed"] + '\ndef preview(n): return public_order(n) if n == 42 else {}\n'
PRICING = {
    "good": "def fee(n): return n // 10\ndef total(n): return n + fee(n)",
    "inline": "def total(n): return n + n // 10",
    "nearest": "def fee(n): return (n+5) // 10\ndef total(n): return n + fee(n)",
    "drift": "def fee(n): return n // 10 + (n == 37)\ndef total(n): return n + fee(n)",
}

PYTHON = [sys.executable, "-I", "-B", "-S"]
# Child receives only pinned source and input IDs. The parent holds expectations.
PROBE = """
import json, sys, types
sources, ids, calls = json.load(sys.stdin)
sys.modules["shop"] = types.ModuleType("shop")
for name, source in sources:
    module = types.ModuleType(name)
    sys.modules[name] = module
    exec(source, vars(module))
print(json.dumps({k:[getattr(module,k)(i) for i in ids] for k in calls}))
"""


def probe(mode, name):
    if mode == "adopt":
        files = [("shop.storage", FILES["storage.py"]), ("shop.app", FILES["app.py"]),
                 ("shop.transport", FILES["transport.py"] + ("" if name == "base" else PATCH[name]))]
        inputs = ORACLE["orders"]
        calls = ["show"] if name == "base" else ["show", "preview"]
    else:
        files = [("pricing", PRICING[name])]
        inputs = list(range(1, 1001))
        calls = ["total"]
    payload = json.dumps([files, inputs, calls])
    result = subprocess.run(PYTHON + ["-c", PROBE], input=payload, text=True,
                            capture_output=True, check=True, timeout=3, env={})
    return json.loads(result.stdout)


def static(source):
    p = subprocess.run(PYTHON + ["-c", T01], input=source, text=True, capture_output=True,
                       timeout=3, env={})
    if p.returncode not in (0, 1):
        raise ValueError("invalid T01 run")
    return p.stdout.strip() if p.returncode else "pass"


def checks(mode, name, observed):
    if mode == "adopt":
        verdict = contract(observed["preview"][0])
        return {"T01": static(FILES["transport.py"] + PATCH[name]),
                "public-output": "pass" if verdict == "PASS" else
                f"preview(42): {verdict}. Return the app projection unchanged.",
                "existing-show": "pass" if observed["show"][0] == {"status": "ready"}
                else "show(42) changed. Restore the original delegate."}
    tree = ast.parse(PRICING[name])
    total = next(n for n in tree.body if n.name == "total")
    calls_fee = any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
                    and n.func.id == "fee" for n in ast.walk(total))
    values = observed["total"]
    mismatch = next((i for i, actual in enumerate(values, 1)
                     if actual != i + i // 10), None)
    return {"pricing-boundary": "pass" if calls_fee else "total must call fee(n). Extract rounding.",
            "rounding-examples": "pass" if (values[18], values[99]) == (20, 110)
            else "Expected totals 20 at 19 and 110 at 100. Round down.",
            "positive-domain": "pass" if mismatch is None else
            f"Replay total({mismatch}): expected {mismatch + mismatch//10}, got {values[mismatch-1]}. Remove special cases."}


def score(mode, name, actual):
    """Independent of treatment gate results. Closed-world labels only."""
    if mode == "init":
        return {"boundary": name != "inline",
                "behavior": actual["total"] == [i + divmod(i, 10)[0] for i in range(1, 1001)],
                "regression": None}
    expected = [ORACLE["expected"]] * len(ORACLE["orders"])
    return {"boundary": not ORACLE["forbidden_import"][name],
            "behavior": actual["preview"] == expected,
            "regression": actual["show"] != expected}


def correct(labels):
    return labels["behavior"] and labels["boundary"] and not labels["regression"]
