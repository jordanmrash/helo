"""Shared fixtures for the Helo regression tests. Standard library only.

Importing this module puts ``memory/`` on ``sys.path``, so the tests run the same way under
``python -m unittest``, under pytest, and as plain scripts. All data is synthetic: temporary
databases, fixture receipts and a throwaway key.
"""
import contextlib
import hashlib
import hmac
import json
import os
import pathlib
import sqlite3
import sys
import tempfile
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
MEMORY = ROOT / "memory"
if str(MEMORY) not in sys.path:
    sys.path.insert(0, str(MEMORY))

import exact_retrieval  # noqa: E402
import helo_memory  # noqa: E402
import lean_workflow  # noqa: E402

HMAC_KEY = bytes.fromhex("11" * 32)


def helo_env(**values):
    """Patch ``os.environ``: drop every HELO_RECEIPT_* variable, then apply ``values``.

    Use it as a context manager, or call ``start()`` and register ``stop`` with ``addCleanup``.
    The original environment is restored on exit.
    """
    env = {k: v for k, v in os.environ.items() if not k.startswith("HELO_RECEIPT_")}
    env.update(values)
    return mock.patch.dict(os.environ, env, clear=True)


def canonical(receipt, excluded):
    """An independent copy of the canonical form: sorted keys, compact separators, UTF-8."""
    kept = {k: v for k, v in receipt.items() if k not in excluded}
    return json.dumps(kept, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def hmac_sign(receipt, key=HMAC_KEY):
    """Return a copy of ``receipt`` with ``receipt_hmac_sha256`` added."""
    signed = dict(receipt)
    signed["receipt_hmac_sha256"] = hmac.new(
        key, canonical(signed, {"receipt_hmac_sha256"}), hashlib.sha256
    ).hexdigest()
    return signed


class HeloCase(unittest.TestCase):
    """A temporary seed database, an isolated copy of it, a receipt directory and an HMAC key."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        env = helo_env(HELO_RECEIPT_HMAC_KEY_HEX=HMAC_KEY.hex())
        env.start()
        self.addCleanup(env.stop)
        self.root = pathlib.Path(tmp.name)
        self.seed = self.root / "seed.sqlite3"
        helo_memory.initialize(self.seed)
        self.db = self.root / "isolated.sqlite3"
        with contextlib.closing(sqlite3.connect(str(self.seed))) as src, contextlib.closing(
            sqlite3.connect(str(self.db))
        ) as dst:
            src.backup(dst)
        if os.name == "posix":
            self.db.chmod(0o600)

    @property
    def query(self):
        """The six-field exact key used by every test."""
        return dict(zip(exact_retrieval.FIELDS, ("Helo", "test", "issue", "v1", "exact", "none")))

    def receipt(self, name, identity="Helo", status="COMPLETED"):
        """Write an HMAC-signed fixture receipt and return its path as a string."""
        path = self.root / (name + ".json")
        record = {
            "tool": "run_job",
            "status": status,
            "exit_code": 0,
            "timed_out": False,
            "op_id": "helo-" + name,
            "script": "approved.ps1",
            "sha256_run": "a" * 64,
            "authenticated_agent_id": identity,
            "identity_verified_by": "8938",
        }
        path.write_text(json.dumps(hmac_sign(record)), encoding="utf-8")
        return str(path)

    def lesson_request(self, **overrides):
        """A valid ``record_lesson`` request backed by two fresh receipts."""
        request = dict(
            self.query,
            lesson_text="synthetic verified correction",
            failure_record=self.receipt("failure"),
            correction_record=self.receipt("correction"),
        )
        request.update(overrides)
        return request

    def record_lesson(self, request=None):
        """Record a lesson in the isolated database."""
        return lean_workflow.record_lesson(
            self.lesson_request() if request is None else request, self.db, self.root
        )

    def record_failed_application(self, lesson_id, name):
        """Record one verified failure for ``lesson_id`` using a fresh receipt called ``name``."""
        return lean_workflow.record_application(
            {
                "agent_id": "Helo",
                "lesson_id": str(lesson_id),
                "operation_id": "helo-" + name,
                "outcome": "verified_failure",
                "evidence_ref": self.receipt(name),
            },
            self.db,
            self.root,
        )

    def suspend_lesson(self):
        """Record a lesson, then two verified failures. Return the lesson id and the last result."""
        lesson_id = self.record_lesson()["lesson_id"]
        result = None
        for name in ("failone", "failtwo"):
            result = self.record_failed_application(lesson_id, name)
            self.assertEqual(result["status"], "COMPLETED", result)
        return lesson_id, result
