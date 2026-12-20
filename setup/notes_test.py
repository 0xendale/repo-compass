"""Run in the installed copy using unittest discovery."""
import ast
import sys
import unittest
from pathlib import Path

SOURCE = Path(__file__).parent / "note_key.py"


def inspect_key(source):
    """Admit a typed composition of total text operations, with no imports or I/O."""
    tree = ast.parse(source)
    if len(tree.body) != 1 or not isinstance(tree.body[0], ast.FunctionDef):
        return False
    function = tree.body[0]
    if len(function.body) != 1 or not isinstance(function.body[0], ast.Return):
        return False
    for path in ("note", "note.strip()", "note.casefold()", "note.lower()",
                 "note.strip().lower()", "note.strip().casefold()", "note.casefold().strip()"):
        expected = ast.parse("def key(note: str) -> str:\n    return " + path)
        if ast.dump(tree) == ast.dump(expected):
            return True
    return False


class Notes(unittest.TestCase):
    def test_public_notes(self):
        self.assertTrue(inspect_key(SOURCE.read_text()), "N1: use only annotated key and permitted text operations")
        sys.path.insert(0, str(SOURCE.parent))
        from bundle import checked_prerequisites
        valid = {"lint": [" Build ", "Build twice"]}
        self.assertEqual(checked_prerequisites(valid, ["lint"]), valid)
        for notes in (["Build", "build"], [" build ", "build"]):
            with self.assertRaises(ValueError, msg="N2: duplicate prerequisite"):
                checked_prerequisites({"lint": notes}, ["lint"])
