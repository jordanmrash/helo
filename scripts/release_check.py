"""Offline public-repository gate. Standard library only; no live-system certification."""
import ast, json, os, pathlib, re, subprocess, sys
ROOT = pathlib.Path(__file__).resolve().parents[1]
def main():
    files = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard"], cwd=ROOT, text=True).splitlines()
    files = sorted(set(files))
    checks = []
    def check(name, fn):
        try:
            fn()
            checks.append({"name": name, "passed": True})
        except Exception as e:
            checks.append({"name": name, "passed": False, "detail": str(e)})
    def require(ok, message):
        if not ok: raise ValueError(message)
    def scan():
        for rel in files:
            p = ROOT / rel
            require(not re.search(r"(?i)(\.(sqlite3?|db|pem|pfx|key)$|(^|/)(logs|secrets)/|(^|/)\.env$)", rel), "Forbidden artifact: " + rel)
            try: text = p.read_text(encoding="utf-8-sig")
            except UnicodeError: continue
            patterns = [r"(?i)[a-z]:[\\/]Users[\\/][^\s\\/]+", r"/(?:Users|home)/[^\s/]+/", r"(?i)https?://[^\s/]*devtunnels\.ms", r"gh[pousr]_" + r"[A-Za-z0-9]{20,}", r"-----BEGIN " + r"(?:RSA |EC |OPENSSH )?PRIVATE KEY-----"]
            require(not any(re.search(x, text) for x in patterns), "Potential disclosure in " + rel)
    def links():
        for rel in files:
            if not rel.endswith(".md"): continue
            text = (ROOT / rel).read_text(encoding="utf-8-sig")
            text = re.sub(r"```.*?```", "", text, flags=re.S)
            for target in re.findall(r"\]\(([^\s)]+)\)", text):
                if re.match(r"^[a-zA-Z]+:", target) or target.startswith("#"): continue
                target = target.split("#")[0]
                require(((ROOT / rel).parent / target).exists(), "Broken local link: " + rel + " -> " + target)
    def syntax():
        for rel in files:
            p = ROOT / rel
            if p.suffix == ".py": ast.parse(p.read_text(encoding="utf-8-sig"), filename=rel)
            if p.suffix == ".json": json.loads(p.read_text(encoding="utf-8-sig"))
    def workflows():
        # Hardening rules for GitHub Actions workflows. Text based, so the gate stays standard library only.
        # 1. every external action is pinned to a full commit hash and the version is in a comment;
        # 2. every job declares its own permissions;
        # 3. no pull_request_target trigger.
        pinned = re.compile(r"^\s*(?:-\s+)?uses:\s*(\S+?)@([0-9a-f]{40})\s+#\s*v\d")
        for rel in files:
            if not re.match(r"^\.github/workflows/[^/]+\.ya?ml$", rel): continue
            lines = (ROOT / rel).read_text(encoding="utf-8-sig").splitlines()
            for number, line in enumerate(lines, 1):
                code = line.split("#")[0]
                require("pull_request_target" not in code, rel + ":" + str(number) + " uses the pull_request_target trigger")
                m = re.match(r"^\s*(?:-\s+)?uses:\s*(\S+)", line)
                if not m or m.group(1).startswith(("./", "docker://")): continue
                require(pinned.match(line), rel + ":" + str(number) + " action is not pinned to a 40-character commit hash with a version comment")
            jobs = None
            current = None
            declared = {}
            for line in lines:
                if re.match(r"^jobs:\s*$", line): jobs = True; continue
                if jobs and re.match(r"^\S", line) and not line.startswith("#"): jobs = False
                if not jobs: continue
                m = re.match(r"^  ([A-Za-z0-9_-]+):\s*$", line)
                if m: current = m.group(1); declared[current] = False; continue
                if current and re.match(r"^    permissions:", line): declared[current] = True
            require(declared, rel + ": no jobs found")
            for name, ok in declared.items():
                require(ok, rel + ": job '" + name + "' does not declare its own permissions")
    def docs_index():
        # Every page in docs/ must be linked from docs/README.md, so no page is orphaned.
        pages = [rel[5:] for rel in files if re.match(r"^docs/[^/]+\.md$", rel) and rel != "docs/README.md"]
        if not pages: return
        require("docs/README.md" in files, "docs/README.md is missing")
        index = (ROOT / "docs" / "README.md").read_text(encoding="utf-8-sig")
        linked = {t.split("#")[0] for t in re.findall(r"\]\(([^\s)]+)\)", index)}
        missing = sorted(p for p in pages if p not in linked)
        require(not missing, "docs/README.md does not link: " + ", ".join(missing))
    def codes():
        # Every rejection code in memory/ must be in docs/API_REFERENCE.md, and every code listed there must exist.
        sources = [rel for rel in files if re.match(r"^memory/[^/]+\.py$", rel)]
        if not sources: return
        require("docs/API_REFERENCE.md" in files, "docs/API_REFERENCE.md is missing")
        shape = r"[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+"
        found = set()
        for rel in sources:
            for node in ast.walk(ast.parse((ROOT / rel).read_text(encoding="utf-8-sig"), filename=rel)):
                if isinstance(node, ast.Constant) and isinstance(node.value, str) and re.fullmatch(shape, node.value) and not node.value.startswith("HELO_"):
                    found.add(node.value)
        text = (ROOT / "docs" / "API_REFERENCE.md").read_text(encoding="utf-8-sig")
        listed = {c for c in re.findall(r"\b(" + shape + r")\b(?!\.[A-Za-z])", text) if not c.startswith("HELO_")}
        require(not found - listed, "Rejection code not in docs/API_REFERENCE.md: " + ", ".join(sorted(found - listed)))
        require(not listed - found, "docs/API_REFERENCE.md lists a code that is not in memory/: " + ", ".join(sorted(listed - found)))
    check("public disclosure patterns and artifact names", scan)
    check("local Markdown link targets (anchors excluded)", links)
    check("Python AST and JSON parsing", syntax)
    check("workflow hardening: pinned actions, per-job permissions, no pull_request_target", workflows)
    check("documentation index: every page in docs/ is linked from docs/README.md", docs_index)
    check("rejection codes: every code in memory/ is in docs/API_REFERENCE.md and no other", codes)
    commands = [[sys.executable, "examples/learning-cycle/run.py"]]
    for cmd in commands:
        def run(cmd=cmd):
            env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
            r = subprocess.run(cmd, cwd=ROOT, env=env, text=True, capture_output=True, timeout=45)
            require(r.returncode == 0, r.stdout + r.stderr)
            print(r.stdout.strip())
        check(" ".join(cmd[1:]), run)
    report = {"scope": "Offline source and synthetic checks only. No live host, authentication or behavioral-parity certification.", "checks": checks, "passed": all(c["passed"] for c in checks)}
    print(json.dumps(report, indent=2))
    if "--json" in sys.argv:
        i = sys.argv.index("--json")
        if i + 1 >= len(sys.argv): raise SystemExit("--json requires an output path")
        pathlib.Path(sys.argv[i+1]).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return 0 if report["passed"] else 1
if __name__ == "__main__": raise SystemExit(main())
