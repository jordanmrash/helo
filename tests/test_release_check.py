"""Tests for the workflow-hardening rule in scripts/release_check.py.

Each test builds a throwaway repository holding one workflow file, runs the gate inside it and
reads the gate's own JSON report. Standard library only; needs ``git`` on PATH.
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
RULE = "workflow hardening"
HASH = "0123456789" * 4  # 40 hex digits, built at run time so no hash literal sits in this file

GOOD = (
    "name: example\n"
    "on:\n"
    "  pull_request:\n"
    "permissions: {}\n"
    "jobs:\n"
    "  build:\n"
    "    runs-on: ubuntu-latest\n"
    "    permissions:\n"
    "      contents: read\n"
    "    steps:\n"
    "      - uses: actions/checkout@" + HASH + " # v7.0.1\n"
    "        with:\n"
    "          persist-credentials: false\n"
    "      - run: echo ok\n"
)


class WorkflowRuleTests(unittest.TestCase):
    def run_rule(self, workflows):
        """Run the gate in a throwaway repository and return the workflow rule's result."""
        scratch = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(scratch.cleanup)
        base = pathlib.Path(scratch.name)
        repo = base / "repo"
        (repo / "scripts").mkdir(parents=True)
        shutil.copy(GATE, repo / "scripts" / "release_check.py")
        example = repo / "examples" / "learning-cycle"
        example.mkdir(parents=True)
        (example / "run.py").write_text("print('stub')\n", encoding="utf-8")
        folder = repo / ".github" / "workflows"
        folder.mkdir(parents=True)
        for name, text in workflows.items():
            (folder / name).write_text(text, encoding="utf-8", newline="\n")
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
        return next(c for c in checks if c["name"].startswith(RULE))

    def assertRuleFails(self, workflows, fragment):
        result = self.run_rule(workflows)
        self.assertFalse(result["passed"], "the rule accepted a workflow it should refuse")
        self.assertIn(fragment, result["detail"])

    def test_hardened_workflow_passes(self):
        self.assertTrue(self.run_rule({"example.yml": GOOD})["passed"])

    def test_the_repositorys_own_workflows_pass(self):
        folder = support.ROOT / ".github" / "workflows"
        workflows = {p.name: p.read_text(encoding="utf-8") for p in sorted(folder.glob("*.yml"))}
        self.assertTrue(workflows, "no workflows found")
        result = self.run_rule(workflows)
        self.assertTrue(result["passed"], result.get("detail"))

    def test_action_pinned_to_a_tag_is_refused(self):
        bad = GOOD.replace("@" + HASH + " # v7.0.1", "@v7")
        self.assertRuleFails({"example.yml": bad}, "example.yml:11 action is not pinned")

    def test_commit_hash_without_a_version_comment_is_refused(self):
        bad = GOOD.replace(" # v7.0.1", "")
        self.assertRuleFails({"example.yml": bad}, "action is not pinned")

    def test_abbreviated_commit_hash_is_refused(self):
        bad = GOOD.replace(HASH, HASH[:7])
        self.assertRuleFails({"example.yml": bad}, "action is not pinned")

    def test_job_without_its_own_permissions_is_refused(self):
        bad = GOOD.replace("    permissions:\n      contents: read\n", "")
        self.assertRuleFails({"example.yml": bad}, "job 'build' does not declare its own permissions")

    def test_pull_request_target_trigger_is_refused(self):
        bad = GOOD.replace("  pull_request:\n", "  pull_request_target:\n")
        self.assertRuleFails({"example.yml": bad}, "uses the pull_request_target trigger")

    def test_workflow_with_no_jobs_is_refused(self):
        self.assertRuleFails({"example.yml": "name: empty\non:\n  push:\n"}, "no jobs found")

    def test_local_action_reference_is_allowed(self):
        local = GOOD + "      - uses: ./local-action\n"
        self.assertTrue(self.run_rule({"example.yml": local})["passed"])


if __name__ == "__main__":
    unittest.main()
