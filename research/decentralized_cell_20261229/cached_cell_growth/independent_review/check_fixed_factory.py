"""Recheck the finite-output gate without rerunning original microbenchmarks."""
from pathlib import Path
import hashlib
import importlib.util
import json
import sys
import numpy as np

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE / "reviewed_fixed_inputs"
assert hashlib.sha256((ROOT / "growth.py").read_bytes()).hexdigest() == "f70d6bb2aff908cb8b712ccdbee3bf29b142fd8e83a08d8db4a7acc8ac620f6e"
assert hashlib.sha256((ROOT / "check_growth.py").read_bytes()).hexdigest() == "8f1fef78e7a4f36fb04943293ceb821564edbbd347090010c13a809f46578612"
spec = importlib.util.spec_from_file_location("independent_fixed_growth", ROOT / "growth.py")
growth = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = growth
spec.loader.exec_module(growth)
try:
    growth.factor_and_fit([[1e-308]], [[1e308]])
except FloatingPointError as error:
    rejection = str(error)
else:
    raise AssertionError("original overflow was not rejected")
good = growth.factor_and_fit([[2., 1.], [1., 3.]], [[1., 0.], [0., 1.]])
assert np.isfinite(good.lower).all() and np.isfinite(good.weight).all()
residual = float(np.max(np.abs(np.array([[2., 1.], [1., 3.]])@good.weight-np.eye(2))))
assert residual < 1e-14
saved = json.loads((ROOT / "RESULTS.json").read_text())
assert saved["completed"] and len(saved["exact"]) == 7 and all(x["passed"] for x in saved["exact"])
assert len(saved["benchmarks"]) == 2 and all(len(x["raw_timings"]) == 9 for x in saved["benchmarks"])
for path, digest in saved["source_sha256"].items():
    assert hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == digest
print(json.dumps(dict(schema="hepta.circuit-growth.independent-fixed-review.v1",
                      original_overflow_rejected=True, rejection=rejection,
                      ordinary_finite_case_accepted=True, maximum_residual=residual,
                      saved_final_result_identity_checked=True, saved_final_cases=7,
                      reran_original_microbenchmarks=False, production_adoption=False), sort_keys=True))
