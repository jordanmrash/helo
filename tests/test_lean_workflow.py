"""Regression tests for the lesson workflow and the database guards.

Synthetic data only: temporary databases, fixture receipts and a throwaway HMAC key.
"""
import contextlib
import json
import os
import pathlib
import sqlite3
import unittest

import helo_support as support  # puts memory/ on sys.path

import exact_retrieval  # noqa: E402
import helo_memory  # noqa: E402
import lean_workflow  # noqa: E402


class LessonWorkflowTests(support.HeloCase):
    def test_seed_database_starts_empty(self):
        status = helo_memory.status(self.seed)
        self.assertEqual((status["memories"], status["lessons"]), (0, 0))

    def test_write_without_an_explicit_database_is_refused(self):
        result = lean_workflow.record_lesson(self.lesson_request())
        self.assertEqual(result["status"], "REJECTED")
        self.assertEqual(result["error"], "PRODUCTION_WRITES_DISABLED")

    def test_tampered_receipt_is_rejected(self):
        tampered = pathlib.Path(self.receipt("tampered"))
        record = json.loads(tampered.read_text(encoding="utf-8"))
        record["status"] = "FAILED"
        tampered.write_text(json.dumps(record), encoding="utf-8")
        request = dict(
            self.query,
            lesson_text="tampered receipt",
            failure_record=str(tampered),
            correction_record=self.receipt("tampered-correction"),
        )
        result = lean_workflow.record_lesson(request, self.db, self.root)
        self.assertEqual(result["error"], "RECEIPT_AUTHENTICATION_FAILED")

    def test_lesson_is_recorded_and_found_by_exact_key(self):
        result = self.record_lesson()
        self.assertEqual(result["status"], "COMPLETED", result)
        found = exact_retrieval.lookup(self.query, self.db)
        self.assertEqual(found["lesson_id"], result["lesson_id"])

    def test_duplicate_lesson_is_rejected(self):
        request = self.lesson_request()
        self.assertEqual(self.record_lesson(request)["status"], "COMPLETED")
        self.assertEqual(self.record_lesson(request)["error"], "DUPLICATE_LESSON")

    def test_receipt_issued_for_another_agent_is_rejected(self):
        request = self.lesson_request(
            problem_signature="different",
            correction_record=self.receipt("acl", identity="ACL"),
        )
        self.assertEqual(self.record_lesson(request)["error"], "AGENT_IDENTITY_UNVERIFIED")

    def test_two_verified_failures_suspend_the_lesson(self):
        _, result = self.suspend_lesson()
        self.assertEqual(result["lesson_status"], "suspended")
        self.assertEqual(result["failures"], 2)

    def test_suspended_lesson_is_not_returned(self):
        self.suspend_lesson()
        self.assertIsNone(exact_retrieval.lookup(self.query, self.db))

    def test_replayed_feedback_operation_is_rejected(self):
        lesson_id, _ = self.suspend_lesson()
        replay = self.record_failed_application(lesson_id, "failtwo")
        self.assertEqual(replay["status"], "REJECTED")

    def test_database_integrity_check_passes_after_the_workflow(self):
        self.suspend_lesson()
        with contextlib.closing(sqlite3.connect(str(self.db))) as connection:
            self.assertEqual(connection.execute("PRAGMA integrity_check").fetchone()[0], "ok")

    def test_seed_database_stays_blank_when_the_workflow_writes(self):
        self.suspend_lesson()
        status = helo_memory.status(self.seed)
        self.assertEqual((status["memories"], status["lessons"]), (0, 0))


class DatabaseGuardTests(support.HeloCase):
    @unittest.skipUnless(os.name == "posix", "POSIX file modes only")
    def test_permissive_file_mode_is_refused(self):
        unsafe = self.root / "unsafe.sqlite3"
        unsafe.write_bytes(b"")
        unsafe.chmod(0o644)
        with self.assertRaises(RuntimeError) as caught:
            helo_memory.connect(unsafe)
        self.assertEqual(str(caught.exception), "INSECURE_DATABASE_PERMISSIONS")

    def test_symbolic_link_database_is_refused(self):
        target = self.root / "target.sqlite3"
        target.write_bytes(b"")
        link = self.root / "linked.sqlite3"
        try:
            link.symlink_to(target)
        except (OSError, NotImplementedError):
            self.skipTest("symbolic links cannot be created here")
        with self.assertRaises(RuntimeError) as caught:
            helo_memory.connect(link)
        self.assertEqual(str(caught.exception), "UNSAFE_DATABASE_PATH")


if __name__ == "__main__":
    unittest.main()
