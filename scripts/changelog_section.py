"""Print one version's section of CHANGELOG.md, for use as release notes. Standard library only.

Usage: python scripts/changelog_section.py VERSION [CHANGELOG]

Exits with status 1 if the section is missing or empty.
"""
import pathlib
import re
import sys


def section(text, version):
    """Return the body of the ``## <version>`` section, without its heading."""
    lines = text.splitlines()
    heading = re.compile(r"^##\s+" + re.escape(version) + r"(\s|$)")
    start = next((i for i, line in enumerate(lines) if heading.match(line)), None)
    if start is None:
        raise ValueError("no section for version " + version)
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    body = "\n".join(lines[start + 1 : end]).strip()
    if not body:
        raise ValueError("the section for version " + version + " is empty")
    return body


def main(argv):
    if len(argv) not in (2, 3):
        print("usage: changelog_section.py VERSION [CHANGELOG]", file=sys.stderr)
        return 2
    default = pathlib.Path(__file__).resolve().parents[1] / "CHANGELOG.md"
    path = pathlib.Path(argv[2]) if len(argv) == 3 else default
    try:
        print(section(path.read_text(encoding="utf-8-sig"), argv[1]))
    except (OSError, ValueError) as error:
        print("error: " + str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
