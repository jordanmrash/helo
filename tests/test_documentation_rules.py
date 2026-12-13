"""Tests for the documentation rules in scripts/release_check.py. Standard library only.

Each test builds a throwaway repository, runs the gate in it and reads that rule's result from the
gate's own JSON report, so every failure the rules are meant to catch is shown to be caught. Needs
``git`` on PATH. The checks of the real documentation are in test_api_reference.py.
"""
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

import helo_support as support

GATE = support.ROOT / "scripts" / "release_check.py"

LIBRARY = (
    "import os\n"
    "def reject():\n"
    "    raise ValueError(\"FIRST_CODE\")\n"
    "def result():\n"
    "    return {\"status\": \"REJECTED\", \"error\": \"SECOND_CODE\"}\n"
    "def message():\n"
    "    raise ValueError(\"invalid query fields\")\n"
    "def key():\n"
    "    return os.environ.get(\"HELO_EXAMPLE_KEY\")\n"
)
REFERENCE = (
    "# Reference\n\n"
    "| Code |\n|---|\n| `FIRST_CODE` |\n| `SECOND_CODE` |\n\n"
    "Set `HELO_EXAMPLE_KEY` and see [the model](MODEL_NOTES.md).\n"
)


class RuleCase(unittest.TestCase):
    def run_rule(self, prefix, files):
        """Run the gate in a throwaway repository and return the named rule's result."""
        scratch = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(scratch.cleanup)
        base = pathlib.Path(scratch.name)
        repo = base / "repo"
        (repo / "scripts").mkdir(parents=True)
        shutil.copy(GATE, repo / "scripts" / "release_check.py")
        example = repo / "examples" / "learning-cycle"
        example.mkdir(parents=True)
        (example / "run.py").write_text("print('stub')\n", encoding="utf-8")
        for name, text in files.items():
            path = repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8", newline="\n")
        subprocess.run(["git", "init", "-q"], cwd=repo, check=True, capture_output=True)
        report = base / "report.json"
        subprocess.run(
            [sys.executable, str(repo / "scripts" / "release_check.py"), "--json", str(report)],
            cwd=repo,
            capture_output=True,
            text=True,
            timeout=60,
        )
        checks = json.loads(report.read_text(encoding="utf-8"))["checks"]
        return next(c for c in checks if c["name"].startswith(prefix))

    def assertRefused(self, result, fragment):
        self.assertFalse(result["passed"], "the rule accepted a repository it should refuse")
        self.assertIn(fragment, result["detail"])


class DocumentationIndexRuleTests(RuleCase):
    PREFIX = "documentation index"

    def rule(self, files):
        return self.run_rule(self.PREFIX, files)

    def test_an_index_that_links_every_page_passes(self):
        files = {"docs/README.md": "[A](A.md)\n[B](B.md#part)\n", "docs/A.md": "# A\n", "docs/B.md": "# B\n"}
        self.assertTrue(self.rule(files)["passed"])

    def test_a_page_missing_from_the_index_is_refused(self):
        files = {"docs/README.md": "[A](A.md)\n", "docs/A.md": "# A\n", "docs/C.md": "# C\n"}
        self.assertRefused(self.rule(files), "docs/README.md does not link: C.md")

    def test_a_page_named_in_text_but_not_linked_is_refused(self):
        files = {"docs/README.md": "See B.md for details.\n", "docs/B.md": "# B\n"}
        self.assertRefused(self.rule(files), "B.md")

    def test_a_missing_index_is_refused(self):
        self.assertRefused(self.rule({"docs/A.md": "# A\n"}), "docs/README.md is missing")

    def test_a_folder_with_no_pages_needs_no_index(self):
        self.assertTrue(self.rule({"docs/README.md": "# Index\n"})["passed"])

    def test_a_repository_without_docs_needs_no_index(self):
        self.assertTrue(self.rule({"README.md": "# Project\n"})["passed"])


class RejectionCodeRuleTests(RuleCase):
    PREFIX = "rejection codes"

    def rule(self, files):
        return self.run_rule(self.PREFIX, files)

    def test_documented_codes_pass(self):
        files = {"memory/m.py": LIBRARY, "docs/API_REFERENCE.md": REFERENCE}
        self.assertTrue(self.rule(files)["passed"])

    def test_a_code_missing_from_the_reference_is_refused(self):
        files = {"memory/m.py": LIBRARY, "docs/API_REFERENCE.md": REFERENCE.replace("| `SECOND_CODE` |\n", "")}
        self.assertRefused(self.rule(files), "Rejection code not in docs/API_REFERENCE.md: SECOND_CODE")

    def test_a_listed_code_that_no_longer_exists_is_refused(self):
        files = {"memory/m.py": LIBRARY, "docs/API_REFERENCE.md": REFERENCE + "| `GONE_CODE` |\n"}
        self.assertRefused(self.rule(files), "lists a code that is not in memory/: GONE_CODE")

    def test_a_missing_reference_is_refused(self):
        self.assertRefused(self.rule({"memory/m.py": LIBRARY}), "docs/API_REFERENCE.md is missing")

    def test_environment_variable_names_are_not_codes(self):
        # HELO_EXAMPLE_KEY is read by the library and named in the reference, and HELO_OTHER_KEY only in the reference.
        reference = REFERENCE + "Also `HELO_OTHER_KEY`.\n"
        self.assertTrue(self.rule({"memory/m.py": LIBRARY, "docs/API_REFERENCE.md": reference})["passed"])

    def test_file_names_in_the_reference_are_not_codes(self):
        self.assertTrue(self.rule({"memory/m.py": LIBRARY, "docs/API_REFERENCE.md": REFERENCE})["passed"])

    def test_a_code_followed_by_a_full_stop_still_counts(self):
        files = {"memory/m.py": LIBRARY, "docs/API_REFERENCE.md": REFERENCE.replace("| `SECOND_CODE` |", "SECOND_CODE. Done")}
        self.assertTrue(self.rule(files)["passed"])

    def test_lower_case_messages_are_not_codes(self):
        # LIBRARY raises ValueError("invalid query fields"); the reference does not list it and must not have to.
        self.assertTrue(self.rule({"memory/m.py": LIBRARY, "docs/API_REFERENCE.md": REFERENCE})["passed"])

    def test_a_repository_without_the_library_needs_no_reference(self):
        self.assertTrue(self.rule({"README.md": "# Project\n"})["passed"])


if __name__ == "__main__":
    unittest.main()
