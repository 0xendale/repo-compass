"""T01. Parse one synthetic shop/transport.py candidate from stdin."""
import ast
import sys

path = "shop/transport.py"
blocked = "shop.storage"


def dependencies(node):
    if isinstance(node, ast.Import):
        yield from (alias.name for alias in node.names)
    elif isinstance(node, ast.ImportFrom):
        if node.level > 1:
            raise ValueError("relative import above fixture package")
        base = node.module or ""
        if node.level:
            base = ("shop." + base).rstrip(".")
        yield base
        if base == "shop":
            yield from ("shop." + alias.name for alias in node.names)


try:
    tree = ast.parse(sys.stdin.read(), filename=path)
    violations = sorted(
        node.lineno for node in ast.walk(tree)
        if any(name == blocked or name.startswith(blocked + ".")
               for name in dependencies(node))
    )
except (SyntaxError, ValueError) as error:
    print(f"{path}: no verdict ({error})", file=sys.stderr)
    sys.exit(2)

for line in violations:
    print(f"{path}:{line} T01: direct shop.storage import. "
          "Use shop.app.public_order(order_id) for the public response.")
sys.exit(1 if violations else 0)
