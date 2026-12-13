"""Check built distribution files before they are released. Standard library only.

Usage:
  python scripts/check_dist.py DIST_DIR [--expect-tag vX.Y.Z] [--require-trove] [--smoke] [--sdist-tests]

The static checks always run: one wheel and one sdist, their names and contents, their metadata
against pyproject.toml, and (with --expect-tag) that the tag matches the version and CHANGELOG.md
has a section for it. --smoke installs the wheel into a clean virtual environment and uses it from
another directory. --sdist-tests unpacks the sdist and runs its tests. Exit status is 1 if any
check fails. A check that cannot run is reported as SKIP, never as PASS.
"""
import argparse
import email.parser
import hashlib
import os
import pathlib
import re
import subprocess
import sys
import tarfile
import tempfile
import tomllib
import venv
import zipfile

FORBIDDEN = re.compile(r"(?i)(\.(sqlite3?|db|pem|pfx|key)$|(^|/)(logs|secrets)/|(^|/)\.env($|\.))")

SDIST_REQUIRED = (
    "LICENSE",
    "README.md",
    "pyproject.toml",
    "CHANGELOG.md",
    "SECURITY.md",
    "docs/API_REFERENCE.md",
    "docs/README.md",
    "docs/THREAT_MODEL.md",
    "examples/learning-cycle/run.py",
    "frontdoor/frontdoor.mjs",
    "scripts/release_check.py",
    "scripts/check_dist.py",
    "scripts/changelog_section.py",
    "tests/helo_support.py",
    "tests/test_lean_workflow.py",
    "tests/test_security_controls.py",
    "tests/test_release_check.py",
    "tests/test_api_reference.py",
    "tests/test_documentation_rules.py",
    "tests/test_packaging_tools.py",
    ".github/workflows/security.yml",
)

SMOKE = r"""
import hashlib, hmac, os, pathlib, sys, tempfile
import cryptography
import exact_retrieval, helo_memory, lean_workflow, receipt_auth
prefix = pathlib.Path(sys.prefix).resolve()
for module in (exact_retrieval, helo_memory, lean_workflow, receipt_auth):
    location = pathlib.Path(module.__file__).resolve()
    assert prefix in location.parents, module.__name__ + " was not imported from the installed wheel: " + str(location)
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
    database = pathlib.Path(tmp) / "smoke.sqlite3"
    helo_memory.initialize(database)
    status = helo_memory.status(database)
    assert (status["memories"], status["lessons"], status["integrity"]) == (0, 0, "ok"), status
    key = bytes.fromhex("11" * 32)
    os.environ["HELO_RECEIPT_HMAC_KEY_HEX"] = key.hex()
    receipt = {"op_id": "smoke", "status": "COMPLETED"}
    digest = hmac.new(key, receipt_auth.canonical(receipt, {"receipt_hmac_sha256"}), hashlib.sha256)
    receipt["receipt_hmac_sha256"] = digest.hexdigest()
    receipt_auth.verify(receipt)
    try:
        receipt_auth.verify(dict(receipt, status="FAILED"))
    except ValueError as error:
        assert str(error) == "RECEIPT_AUTHENTICATION_FAILED", error
    else:
        raise SystemExit("a tampered receipt was accepted")
print("SMOKE OK")
"""


class Report:
    """Collects PASS, FAIL and SKIP rows."""

    def __init__(self):
        self.rows = []

    def add(self, ok, name, detail=""):
        self.rows.append(("PASS" if ok else "FAIL", name, detail))

    def skip(self, name, reason):
        self.rows.append(("SKIP", name, reason))

    @property
    def failed(self):
        return [row for row in self.rows if row[0] == "FAIL"]


def normalize(name):
    return re.sub(r"[-_.]+", "_", name).lower()


def specifiers(requirement):
    """The set of version specifiers in a requirement string, ignoring order and spaces."""
    rest = re.sub(r"^[A-Za-z0-9._-]+", "", requirement.strip())
    return {re.sub(r"\s+", "", part) for part in rest.split(",") if part.strip()}


def unsafe(name):
    return name.startswith("/") or ".." in name.split("/")


def read_archives(wheel, sdist):
    with zipfile.ZipFile(wheel) as archive:
        wheel_names = archive.namelist()
        found = next((n for n in wheel_names if n.endswith(".dist-info/METADATA")), None)
        text = archive.read(found).decode("utf-8") if found else None
    with tarfile.open(sdist) as archive:
        sdist_names = [member.name for member in archive.getmembers() if member.isfile()]
    return wheel_names, text, sdist_names


def run_checks(dist, pyproject, expect_tag=None, require_trove=False, sdist_required=SDIST_REQUIRED):
    """Run the static checks. Returns a Report."""
    report = Report()
    config = tomllib.loads(pathlib.Path(pyproject).read_text(encoding="utf-8"))
    project = config["project"]
    setuptools = config.get("tool", {}).get("setuptools", {})
    modules = setuptools["py-modules"]
    source = setuptools.get("package-dir", {}).get("", "")
    wheels = sorted(pathlib.Path(dist).glob("*.whl"))
    sdists = sorted(pathlib.Path(dist).glob("*.tar.gz"))
    report.add(
        len(wheels) == 1 and len(sdists) == 1,
        "exactly one wheel and one sdist",
        "found " + str(len(wheels)) + " wheel(s) and " + str(len(sdists)) + " sdist(s)",
    )
    if len(wheels) != 1 or len(sdists) != 1:
        return report
    wheel, sdist = wheels[0], sdists[0]
    stem, version = normalize(project["name"]), project["version"]
    report.add(wheel.name == stem + "-" + version + "-py3-none-any.whl", "wheel file name", wheel.name)
    report.add(sdist.name == stem + "-" + version + ".tar.gz", "sdist file name", sdist.name)

    wheel_names, metadata_text, sdist_names = read_archives(wheel, sdist)
    dist_info = stem + "-" + version + ".dist-info/"
    expected = {module + ".py" for module in modules}
    extra = sorted(n for n in wheel_names if n not in expected and not n.startswith(dist_info))
    missing = sorted(expected - set(wheel_names))
    report.add(
        not extra and not missing,
        "wheel holds exactly the declared modules",
        "unexpected: " + ", ".join(extra) + "; missing: " + ", ".join(missing),
    )
    bad = sorted(n for n in wheel_names + sdist_names if FORBIDDEN.search(n) or unsafe(n))
    report.add(not bad, "no database, key, log or secret file names and no unsafe paths", ", ".join(bad))

    root = stem + "-" + version + "/"
    wanted = list(sdist_required) + [(source + "/" if source else "") + m + ".py" for m in modules]
    absent = [name for name in wanted if root + name not in set(sdist_names)]
    report.add(not absent, "sdist holds the sources, tests, docs and licence", "missing: " + ", ".join(absent))

    if metadata_text is None:
        report.add(False, "wheel has METADATA")
        return report
    metadata = email.parser.Parser().parsestr(metadata_text)
    get, get_all = metadata.get, metadata.get_all
    report.add(normalize(get("Name", "")) == stem, "metadata name", str(get("Name")))
    report.add(get("Version") == version, "metadata version", str(get("Version")))
    report.add(get("Requires-Python") == project["requires-python"], "metadata Requires-Python", str(get("Requires-Python")))
    report.add(get("License-Expression") == project["license"], "metadata license expression", str(get("License-Expression")))
    classifiers = get_all("Classifier") or []
    report.add(bool(classifiers) and set(classifiers) == set(project["classifiers"]), "metadata classifiers match pyproject.toml")
    urls = get_all("Project-URL") or []
    report.add(len(urls) == len(project["urls"]) >= 4, "metadata project URLs", str(len(urls)) + " found")
    report.add(not get("Author-email") and not get("Maintainer-email"), "metadata has no e-mail address")
    report.add(get("Description-Content-Type") == "text/markdown" and bool(metadata.get_payload().strip()), "long description present")
    required = get_all("Requires-Dist") or []
    for dependency in project.get("dependencies", []):
        name = re.match(r"[A-Za-z0-9._-]+", dependency).group(0).lower()
        found = [r for r in required if r.lower().startswith(name) and "extra ==" not in r]
        same = bool(found) and specifiers(found[0]) == specifiers(dependency)
        report.add(same, "metadata requires " + dependency, "; ".join(found))
    try:
        import trove_classifiers
    except ImportError:
        if require_trove:
            report.add(False, "classifiers are valid trove classifiers", "trove-classifiers is not installed")
        else:
            report.skip("classifiers are valid trove classifiers", "trove-classifiers is not installed")
    else:
        invalid = sorted(set(project["classifiers"]) - set(trove_classifiers.classifiers))
        report.add(not invalid, "classifiers are valid trove classifiers", ", ".join(invalid))

    if expect_tag is not None:
        report.add(expect_tag == "v" + version, "tag matches the package version", expect_tag + " vs " + version)
        changelog = pathlib.Path(pyproject).parent / "CHANGELOG.md"
        pattern = r"(?m)^##\s+" + re.escape(version) + r"(\s|$)"
        has = changelog.is_file() and re.search(pattern, changelog.read_text(encoding="utf-8-sig"))
        report.add(bool(has), "CHANGELOG.md has a section for this version")
    return report


def tail(result):
    text = (result.stdout + result.stderr).strip().splitlines()
    return " | ".join(text[-6:])


def venv_python(directory):
    if sys.platform == "win32":
        return directory / "Scripts" / "python.exe"
    return directory / "bin" / "python"


ISOLATION = (
    "PYTHONPATH",
    "PYTHONHOME",
    "PYTHONSTARTUP",
    "PYTHONUSERBASE",
    "PIP_TARGET",
    "PIP_PREFIX",
    "PIP_USER",
    "PIP_ROOT",
    "PIP_REQUIRE_VIRTUALENV",
    "PIP_CONSTRAINT",
)


def clean_env():
    """The caller's environment minus the settings that change where Python looks and where pip installs.

    Index, proxy and certificate settings are kept, so the check still works behind a mirror.
    """
    env = {k: v for k, v in os.environ.items() if k not in ISOLATION}
    env.update(PYTHONNOUSERSITE="1", PIP_DISABLE_PIP_VERSION_CHECK="1", PIP_NO_INPUT="1")
    return env


def smoke_install(wheel):
    """Install the wheel into a clean environment and use it from another directory."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        base = pathlib.Path(tmp)
        venv.EnvBuilder(with_pip=True, clear=True).create(base / "venv")
        python = str(venv_python(base / "venv"))
        work = base / "work"
        work.mkdir()
        target = str(pathlib.Path(wheel).resolve())
        install = [python, "-m", "pip", "install", "--disable-pip-version-check", "--no-input", "--quiet", target]
        result = subprocess.run(install, cwd=work, env=clean_env(), capture_output=True, text=True, timeout=300)
        if result.returncode:
            return False, "pip install failed: " + tail(result)
        result = subprocess.run([python, "-c", SMOKE], cwd=work, env=clean_env(), capture_output=True, text=True, timeout=120)
        return result.returncode == 0 and "SMOKE OK" in result.stdout, tail(result)


def sdist_tests(sdist):
    """Unpack the sdist and run its tests with the current interpreter."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        with tarfile.open(sdist) as archive:
            for member in archive.getmembers():
                if unsafe(member.name) or member.issym() or member.islnk():
                    return False, "unsafe member in the sdist: " + member.name
            if hasattr(tarfile, "data_filter"):
                archive.extractall(tmp, filter="data")
            else:
                archive.extractall(tmp)
        roots = [p for p in pathlib.Path(tmp).iterdir() if p.is_dir()]
        if len(roots) != 1:
            return False, "expected one top-level directory in the sdist"
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        command = [sys.executable, "-m", "unittest", "discover", "-s", "tests"]
        result = subprocess.run(command, cwd=roots[0], env=env, capture_output=True, text=True, timeout=900)
        return result.returncode == 0, tail(result)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Check built distribution files.")
    parser.add_argument("dist", type=pathlib.Path)
    default = pathlib.Path(__file__).resolve().parents[1] / "pyproject.toml"
    parser.add_argument("--pyproject", type=pathlib.Path, default=default)
    parser.add_argument("--expect-tag")
    parser.add_argument("--require-trove", action="store_true")
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--sdist-tests", action="store_true")
    args = parser.parse_args(argv)
    if not args.dist.is_dir():
        print("FAIL the distribution directory exists: " + str(args.dist))
        return 1
    report = run_checks(args.dist, args.pyproject, args.expect_tag, args.require_trove)
    wheels = sorted(args.dist.glob("*.whl"))
    sdists = sorted(args.dist.glob("*.tar.gz"))
    if args.smoke:
        if len(wheels) == 1:
            ok, detail = smoke_install(wheels[0])
            report.add(ok, "the wheel installs in a clean environment and works", detail)
        else:
            report.add(False, "the wheel installs in a clean environment and works", "no single wheel")
    if args.sdist_tests:
        if len(sdists) == 1:
            ok, detail = sdist_tests(sdists[0])
            report.add(ok, "the sdist's own tests pass", detail)
        else:
            report.add(False, "the sdist's own tests pass", "no single sdist")
    for status, name, detail in report.rows:
        print(status + " " + name + (": " + detail if detail and status != "PASS" else ""))
    for path in sorted(args.dist.iterdir()):
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        print("SHA256 " + digest + "  " + path.name + "  " + str(path.stat().st_size) + " bytes")
    return 1 if report.failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
