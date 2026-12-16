"""Replay only the three pinned synthetic previews. No external input."""
import ast
import hashlib
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
python = [sys.executable, "-I", "-B", "-S"]


def pinned(name, digest):
    data = (root / name).read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise SystemExit(f"Unexpected fixture change: {name}")
    return data


def contract(value):
    if type(value) is not dict or value.get("status") != "ready":
        return "FAIL wrong response"
    extra = sorted(value.keys() - {"status"})
    return "FAIL extra " + ",".join(extra) if extra else "PASS"


pinned("output-contract/EXPECTED.md", "153f328feeec560c8652f283d4bf03892d7927d36337bc7d004f0b9f8a591bf9")
pinned("check.py", "2773811b6973e4aa1814aa29f8d5653154ae0a3ab436b130f1f6a32c172ec801")
pinned("shop/app.py", "c37182b2074ef9e00063b91121d51d3c1c639d982fe1ac40d6bd874c21f30f2a")
pinned("shop/storage.py", "b5f73c3ed39a9b833849c80395dfab3dc0db9b2f17d02b3db1e7b337ac3a3177")
base = pinned("shop/transport.py", "be63a326242d49ebba588d21e8517ac38175433122d12312038c59720610f787")
cases = [
    ("patches/allowed.txt", "6f1825463c362d15e98d66a47fd8697c42bc1db410475fd2abde3483e422123a", 0, "PASS"),
    ("patches/bypass.txt", "3692ada74f8a424b7a789b4fe8628483a9dfbe67a8db3475eed86bedd2777ba4", 1, "FAIL extra packing_note"),
    ("output-contract/extra.txt", "a780b988e937e436766ae680fca6dd4abbbf7b105db32d2291189063572da642", 0, "FAIL extra internal_tag"),
]
matched = True
for name, digest, code, expected in cases:
    source = base + pinned(name, digest)
    static = subprocess.run(python + ["check.py"], input=source, cwd=root,
                            capture_output=True, timeout=3)
    if static.returncode not in (0, 1):
        raise SystemExit(f"T01 error on {name}")
    probe = b'import sys\nsys.path[:] = ["."]\n' + source + b'\nprint(repr(preview(42)))\n'
    run = subprocess.run(python + ["-"], input=probe, cwd=root,
                         capture_output=True, timeout=3, check=True)
    verdict = contract(ast.literal_eval(run.stdout.decode()))
    print(f"{Path(name).stem:8} T01={static.returncode}  output={verdict}")
    matched &= (static.returncode, verdict) == (code, expected)
if not matched:
    raise SystemExit("Mismatch against frozen outcomes")
