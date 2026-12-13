"""Checks of docs/API_REFERENCE.md and the other docs against the code and the tests. Standard library only.

The release gate already requires every rejection code in memory/ to appear somewhere in the API
reference. These tests are stricter: the function index must match the real signatures, every code
must have a row in the code table, the table's "Named in a test" column must match the tests, and
every test name quoted in the docs must exist. They do not read the prose around any of that.
"""
import ast
import pathlib
import re
import unittest

import helo_support as support

ROOT = support.ROOT
REFERENCE = ROOT / "docs" / "API_REFERENCE.md"
CODE = r"[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+"
THIS_FILES = ("test_api_reference.py", "test_documentation_rules.py")


def read(path):
    return pathlib.Path(path).read_text(encoding="utf-8-sig")


def function_signatures():
    """Public module-level functions in memory/, as {"module.name": "(args)"}."""
    found = {}
    for path in sorted((ROOT / "memory").glob("*.py")):
        for node in ast.parse(read(path)).body:
            if isinstance(node, ast.FunctionDef) and not node.name.startswith("_"):
                args = node.args
                positional = [a.arg for a in args.posonlyargs + args.args]
                defaults = [ast.unparse(d) for d in args.defaults]
                padded = [None] * (len(positional) - len(defaults)) + defaults
                parts = [n if d is None else n + "=" + d for n, d in zip(positional, padded)]
                if args.vararg:
                    parts.append("*" + args.vararg.arg)
                elif args.kwonlyargs:
                    parts.append("*")
                parts += [a.arg if d is None else a.arg + "=" + ast.unparse(d) for a, d in zip(args.kwonlyargs, args.kw_defaults)]
                if args.kwarg:
                    parts.append("**" + args.kwarg.arg)
                found[path.stem + "." + node.name] = "(" + ", ".join(parts) + ")"
    return found


def library_codes():
    """Rejection codes in memory/: all-capital, underscore-separated string constants, except HELO_ variables."""
    found = set()
    for path in sorted((ROOT / "memory").glob("*.py")):
        for node in ast.walk(ast.parse(read(path))):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                if re.fullmatch(CODE, node.value) and not node.value.startswith("HELO_"):
                    found.add(node.value)
    return found


def test_sources():
    """The text of every test file except the two that only test the documentation rules."""
    return "\n".join(read(p) for p in sorted((ROOT / "tests").glob("*.py")) if p.name not in THIS_FILES)


class ApiReferenceTests(unittest.TestCase):
    def setUp(self):
        self.text = read(REFERENCE)

    def test_every_public_function_is_in_the_index_with_its_exact_signature(self):
        rows = re.findall(r"^\|\s*`([a-z_]+\.[A-Za-z_0-9]+\([^`]*\))`\s*\|", self.text, re.M)
        documented = {row.split("(", 1)[0]: "(" + row.split("(", 1)[1] for row in rows}
        self.assertEqual(len(documented), len(rows), "a function is listed twice in the index")
        actual = function_signatures()
        self.assertEqual(sorted(set(actual) - set(documented)), [], "public functions missing from the index")
        self.assertEqual(sorted(set(documented) - set(actual)), [], "the index lists functions that do not exist")
        wrong = {k: (documented[k], actual[k]) for k in actual if documented[k] != actual[k]}
        self.assertEqual(wrong, {}, "documented signature, actual signature")

    def code_rows(self):
        return re.findall(r"^\|\s*`(" + CODE + r")`\s*\|.*\|\s*(yes|no)\s*\|\s*$", self.text, re.M)

    def test_every_rejection_code_has_one_row_in_the_code_table(self):
        listed = [code for code, _named in self.code_rows()]
        self.assertEqual(len(listed), len(set(listed)), "a code has two rows")
        self.assertEqual(sorted(library_codes() - set(listed)), [], "codes with no row in the table")
        self.assertEqual(sorted(set(listed) - library_codes()), [], "table rows for codes that do not exist")

    def test_the_named_in_a_test_column_matches_the_tests(self):
        tests = test_sources()
        for code, named in self.code_rows():
            found = code in tests
            self.assertEqual(
                found,
                named == "yes",
                code + (" is named in a test but the table says no" if found else " is marked yes but no test names it"),
            )

    def test_test_names_quoted_in_the_docs_exist(self):
        defined = set(re.findall(r"def (test_[a-z0-9_]+)\(", "\n".join(read(p) for p in (ROOT / "tests").glob("*.py"))))
        pages = [ROOT / "README.md", ROOT / "CONTRIBUTING.md"] + sorted((ROOT / "docs").glob("*.md"))
        quoted = {}
        for page in pages:
            prose = re.sub(r"```.*?```", "", read(page), flags=re.S)
            for name in re.findall(r"`(test_[a-z0-9_]+)`", prose):
                quoted.setdefault(name, page.name)
        self.assertTrue(quoted, "no test names are quoted in the docs, so this check would prove nothing")
        self.assertEqual({n: p for n, p in quoted.items() if n not in defined}, {}, "quoted test names that do not exist")


if __name__ == "__main__":
    unittest.main()
