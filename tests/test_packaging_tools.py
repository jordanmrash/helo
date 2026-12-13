"""Tests for scripts/changelog_section.py and scripts/check_dist.py. Standard library only.

The distribution checker is tested on small synthetic wheels and sdists, so every failure it is
meant to catch is shown to be caught. The install and sdist-test steps need network access and are
exercised by the package workflow, not here.
"""
import contextlib
import importlib.util
import io
import pathlib
import tarfile
import tempfile
import unittest
import zipfile

import helo_support as support


def load(name):
    path = support.ROOT / "scripts" / (name + ".py")
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


changelog_section = load("changelog_section")
check_dist = load("check_dist")

CHANGELOG = (
    "# Changelog\n\n"
    "## 0.4.0 - 2026-12-20\n\n- Added a thing.\n- Fixed a thing.\n\n"
    "## 0.3.0 - 2026-12-12\n\n- Older change.\n\n"
    "## 0.2.0 - 2026-12-03\n\n"
)


class ChangelogSectionTests(unittest.TestCase):
    def test_returns_only_the_requested_section(self):
        body = changelog_section.section(CHANGELOG, "0.4.0")
        self.assertEqual(body, "- Added a thing.\n- Fixed a thing.")

    def test_stops_at_the_next_heading(self):
        body = changelog_section.section(CHANGELOG, "0.3.0")
        self.assertEqual(body, "- Older change.")

    def test_missing_version_is_refused(self):
        with self.assertRaises(ValueError):
            changelog_section.section(CHANGELOG, "0.5.0")

    def test_a_prefix_of_a_version_does_not_match(self):
        with self.assertRaises(ValueError):
            changelog_section.section(CHANGELOG, "0.3")

    def test_empty_section_is_refused(self):
        with self.assertRaises(ValueError):
            changelog_section.section(CHANGELOG, "0.2.0")

    def test_command_line_prints_the_section_and_reports_errors(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            path = pathlib.Path(tmp) / "CHANGELOG.md"
            path.write_text(CHANGELOG, encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(changelog_section.main(["x", "0.3.0", str(path)]), 0)
            self.assertEqual(out.getvalue().strip(), "- Older change.")
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                self.assertEqual(changelog_section.main(["x", "9.9.9", str(path)]), 1)
            self.assertIn("no section for version 9.9.9", err.getvalue())


PYPROJECT = """[project]
name = "demo-pkg"
version = "1.2.3"
requires-python = ">=3.11"
license = "MIT"
dependencies = ["cryptography>=44,<52"]
classifiers = ["Programming Language :: Python :: 3"]

[project.urls]
Homepage = "https://example.invalid/a"
Source = "https://example.invalid/b"
Issues = "https://example.invalid/c"
Changelog = "https://example.invalid/d"

[tool.setuptools]
package-dir = {"" = "src"}
py-modules = ["alpha", "beta"]
"""

METADATA = [
    ("Metadata-Version", "2.4"),
    ("Name", "demo-pkg"),
    ("Version", "1.2.3"),
    ("Requires-Python", ">=3.11"),
    ("License-Expression", "MIT"),
    ("Classifier", "Programming Language :: Python :: 3"),
    ("Project-URL", "Homepage, https://example.invalid/a"),
    ("Project-URL", "Source, https://example.invalid/b"),
    ("Project-URL", "Issues, https://example.invalid/c"),
    ("Project-URL", "Changelog, https://example.invalid/d"),
    ("Requires-Dist", "cryptography<52,>=44"),
    ("Description-Content-Type", "text/markdown"),
]
REQUIRED = ("LICENSE", "README.md")


def metadata_text(drop=(), extra=(), replace=None):
    fields = [(k, (replace or {}).get(k, v)) for k, v in METADATA if k not in drop] + list(extra)
    return "".join(k + ": " + v + "\n" for k, v in fields) + "\nA long description.\n"


class CheckDistTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.base = pathlib.Path(tmp.name)
        self.dist = self.base / "dist"
        self.dist.mkdir()
        self.pyproject = self.base / "pyproject.toml"
        self.pyproject.write_text(PYPROJECT, encoding="utf-8")
        (self.base / "CHANGELOG.md").write_text("# Changelog\n\n## 1.2.3 - 2026-01-01\n\n- x\n", encoding="utf-8")

    def wheel(self, name="demo_pkg-1.2.3-py3-none-any.whl", files=None, metadata=None):
        files = {"alpha.py": "a = 1\n", "beta.py": "b = 2\n"} if files is None else files
        with zipfile.ZipFile(self.dist / name, "w") as archive:
            for member, content in files.items():
                archive.writestr(member, content)
            archive.writestr("demo_pkg-1.2.3.dist-info/METADATA", metadata_text() if metadata is None else metadata)

    def sdist(self, name="demo_pkg-1.2.3.tar.gz", files=None):
        root = "demo_pkg-1.2.3/"
        names = ["LICENSE", "README.md", "src/alpha.py", "src/beta.py"] if files is None else files
        with tarfile.open(self.dist / name, "w:gz") as archive:
            for member in names:
                data = b"x\n"
                info = tarfile.TarInfo(member if member.startswith(("..", "/")) else root + member)
                info.size = len(data)
                archive.addfile(info, io.BytesIO(data))

    def good(self):
        self.wheel()
        self.sdist()

    def check(self, **options):
        options.setdefault("sdist_required", REQUIRED)
        return check_dist.run_checks(self.dist, self.pyproject, **options)

    def failed_names(self, report):
        return [name for _status, name, _detail in report.failed]

    def test_a_correct_pair_passes(self):
        self.good()
        report = self.check()
        self.assertEqual(report.failed, [], report.rows)

    def test_a_missing_dist_directory_is_reported_by_the_command_line(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = check_dist.main([str(self.base / "absent")])
        self.assertEqual(code, 1)
        self.assertIn("FAIL", out.getvalue())

    def test_two_wheels_are_refused(self):
        self.good()
        self.wheel(name="demo_pkg-1.2.3-py2-none-any.whl")
        self.assertIn("exactly one wheel and one sdist", self.failed_names(self.check()))

    def test_a_test_file_in_the_wheel_is_refused(self):
        self.sdist()
        self.wheel(files={"alpha.py": "", "beta.py": "", "tests/test_x.py": ""})
        self.assertIn("wheel holds exactly the declared modules", self.failed_names(self.check()))

    def test_a_declared_module_missing_from_the_wheel_is_refused(self):
        self.sdist()
        self.wheel(files={"alpha.py": ""})
        self.assertIn("wheel holds exactly the declared modules", self.failed_names(self.check()))

    def test_a_database_file_in_the_wheel_is_refused(self):
        self.sdist()
        self.wheel(files={"alpha.py": "", "beta.py": "", "memory.sqlite3": ""})
        names = self.failed_names(self.check())
        self.assertIn("no database, key, log or secret file names and no unsafe paths", names)

    def test_a_key_file_in_the_sdist_is_refused(self):
        self.wheel()
        self.sdist(files=["LICENSE", "README.md", "src/alpha.py", "src/beta.py", "secrets/token.pem"])
        names = self.failed_names(self.check())
        self.assertIn("no database, key, log or secret file names and no unsafe paths", names)

    def test_an_unsafe_path_in_the_sdist_is_refused(self):
        self.wheel()
        self.sdist(files=["LICENSE", "README.md", "src/alpha.py", "src/beta.py", "../escape.py"])
        names = self.failed_names(self.check())
        self.assertIn("no database, key, log or secret file names and no unsafe paths", names)

    def test_a_required_file_missing_from_the_sdist_is_refused(self):
        self.wheel()
        self.sdist(files=["README.md", "src/alpha.py", "src/beta.py"])
        self.assertIn("sdist holds the sources, tests, docs and licence", self.failed_names(self.check()))

    def test_a_source_module_missing_from_the_sdist_is_refused(self):
        self.wheel()
        self.sdist(files=["LICENSE", "README.md", "src/alpha.py"])
        self.assertIn("sdist holds the sources, tests, docs and licence", self.failed_names(self.check()))

    def test_a_metadata_version_mismatch_is_refused(self):
        self.sdist()
        self.wheel(metadata=metadata_text(replace={"Version": "9.9.9"}))
        self.assertIn("metadata version", self.failed_names(self.check()))

    def test_an_author_e_mail_in_the_metadata_is_refused(self):
        self.sdist()
        address = "Someone <someone" + "@" + "example.invalid>"  # built at run time: no address literal in the source
        self.wheel(metadata=metadata_text(extra=[("Author-email", address)]))
        self.assertIn("metadata has no e-mail address", self.failed_names(self.check()))

    def test_missing_classifiers_are_refused(self):
        self.sdist()
        self.wheel(metadata=metadata_text(drop={"Classifier"}))
        self.assertIn("metadata classifiers match pyproject.toml", self.failed_names(self.check()))

    def test_a_changed_dependency_range_is_refused(self):
        self.sdist()
        self.wheel(metadata=metadata_text(replace={"Requires-Dist": "cryptography<99,>=1"}))
        names = self.failed_names(self.check())
        self.assertIn("metadata requires cryptography>=44,<52", names)

    def test_the_tag_must_match_the_version(self):
        self.good()
        self.assertEqual(self.check(expect_tag="v1.2.3").failed, [])
        self.assertIn("tag matches the package version", self.failed_names(self.check(expect_tag="v1.2.4")))

    def test_the_changelog_must_have_a_section_for_the_version(self):
        self.good()
        (self.base / "CHANGELOG.md").write_text("# Changelog\n\n## 0.1.0 - 2026-01-01\n\n- x\n", encoding="utf-8")
        names = self.failed_names(self.check(expect_tag="v1.2.3"))
        self.assertIn("CHANGELOG.md has a section for this version", names)

    @unittest.skipUnless(importlib.util.find_spec("trove_classifiers"), "trove-classifiers is not installed")
    def test_an_invalid_classifier_is_refused(self):
        self.pyproject.write_text(PYPROJECT.replace("Programming Language :: Python :: 3", "Not :: A :: Classifier"))
        self.sdist()
        self.wheel(metadata=metadata_text(replace={"Classifier": "Not :: A :: Classifier"}))
        self.assertIn("classifiers are valid trove classifiers", self.failed_names(self.check()))

    def test_a_missing_trove_classifiers_package_is_a_skip_unless_required(self):
        self.good()
        if importlib.util.find_spec("trove_classifiers"):
            self.skipTest("trove-classifiers is installed here")
        self.assertIn("classifiers are valid trove classifiers", [n for s, n, _ in self.check().rows if s == "SKIP"])
        self.assertIn("classifiers are valid trove classifiers", self.failed_names(self.check(require_trove=True)))

    def test_the_specifier_comparison_ignores_order_and_spaces(self):
        self.assertEqual(check_dist.specifiers("cryptography>=44,<52"), check_dist.specifiers("cryptography<52, >=44"))


if __name__ == "__main__":
    unittest.main()
