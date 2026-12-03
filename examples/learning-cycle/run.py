"""Run both shipped regression suites against temporary synthetic data, not a live agent."""
import importlib.util, pathlib, runpy, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "memory"))
print("SYNTHETIC ONLY: temporary stores and fixture receipts; no live caller.")
runpy.run_path(str(ROOT / "tests/test_lean_workflow.py"), run_name="__main__")
if importlib.util.find_spec("cryptography") is None:
    print("SKIP Ed25519 checks: run `pip install .` to add the cryptography package.")
else:
    runpy.run_path(str(ROOT / "tests/test_security_controls.py"), run_name="__main__")
