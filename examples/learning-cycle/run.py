"""Run the lesson-cycle and receipt-authentication tests against temporary synthetic data.

No live agent, tenant or production store is contacted. The Ed25519 tests need the
``cryptography`` package (``pip install .``) and are reported as skipped without it.
"""
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "tests"))

print("SYNTHETIC ONLY: temporary stores and fixture receipts; no live caller.")
suite = unittest.defaultTestLoader.loadTestsFromNames(["test_lean_workflow", "test_security_controls"])
result = unittest.TextTestRunner(stream=sys.stdout, verbosity=2).run(suite)
raise SystemExit(0 if result.wasSuccessful() else 1)
