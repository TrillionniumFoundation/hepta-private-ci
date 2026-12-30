"""Recheck four remaining counterexamples and existing positive controls only."""
import copy
import hashlib
import importlib.util
import json
import tempfile
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
source = (ROOT / "prospective.py").read_bytes()
source_hash = hashlib.sha256(source).hexdigest()
assert source_hash == "31da38f816ee1808c18af1f631a6bd1a42d29e85cbf8af28d22c82dcac8cc3ec"
p = types.ModuleType("final_reviewed_prospective")
exec(compile(source, "final_reviewed_prospective.py", "exec"), p.__dict__)
spec = importlib.util.spec_from_file_location("independent_fixture", ROOT / "independent_prospective_review.py")
fixture_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture_module)
cases = []


def record(name, actual, expected, details=None):
    cases.append({"case": name, "actual": actual, "expected": expected,
                  "passed": type(actual) is type(expected) and actual == expected, "details": details})


def row_case(name, change=None, expected=0):
    plan, row = fixture_module.fixture(p)
    if change:
        change(plan, row)
    result = p.audit_rows(plan, [row], 1500)
    record(name, result["accepted_rows"], expected, result["results"])


row_case("valid_metadata_baseline", expected=1)
row_case("row_model_fit_time_float", lambda a, b: b["candidate_model"].update(all_fits_completed_ms=900.0))


def bool_alias(plan, row):
    for role in ("parent", "candidate"):
        plan[role]["all_fits_completed_ms"] = 1
        row[role + "_model"]["all_fits_completed_ms"] = True
    row["plan_sha256"] = p.digest(plan)


row_case("row_model_fit_time_bool", bool_alias)
for role in ("parent", "candidate"):
    row_case(role + "_prediction_after_label", lambda a, b, r=role: b.update({
        r + "_forward_started_ms": 1461, r + "_forward_completed_ms": 1462,
        r + "_prediction_committed_ms": 1463}))
plan, row = fixture_module.fixture(p)
bad = copy.deepcopy(row)
bad["candidate_prediction_sha256"] = None
result = p.audit_rows(plan, [bad, row], 1500)
record("invalid_duplicate_does_not_preempt_valid", result["accepted_rows"], 1, result["results"])
with tempfile.TemporaryDirectory() as directory:
    path = Path(directory) / "overflow.json"
    path.write_text('{"v":1e999}')
    try:
        value = p.load_json(path)
        record("json_overflow_rejected", False, True, repr(value))
    except ValueError as error:
        record("json_overflow_rejected", True, True, str(error))
cap = {key: p.digest(key) for key in p.CAPTURE_PINS}
cap.update(stage="scorer.1_input", feature_bytes_sha256=p.digest("features"), prefix_tensors={})
result = p.activation_reuse("scorer.1_input", cap, copy.deepcopy(cap))
record("valid_cache", result["compatible"], True, result)
request = copy.deepcopy(cap)
del request["feature_bytes_sha256"]
result = p.activation_reuse("scorer.1_input", cap, request)
record("optional_requested_feature_hash", result["compatible"], True, result)
output = {"schema": "hepta.wsp.final-independent-targeted-review.v1",
          "source_sha256": source_hash,
          "qualification_source_sha256": hashlib.sha256((ROOT / "qualify_prospective.py").read_bytes()).hexdigest(),
          "mathematics_sha256": hashlib.sha256((ROOT / "MATHEMATICS_ZH.md").read_bytes()).hexdigest(),
          "test_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
          "fixture_source_sha256": hashlib.sha256((ROOT / "independent_prospective_review.py").read_bytes()).hexdigest(),
          "synthetic_adversarial_controls": True, "actual_market_rows": 0,
          "case_count": len(cases), "passed": all(c["passed"] for c in cases), "cases": cases}
Path(__file__).with_name("final_targeted_results.json").write_text(json.dumps(output, indent=2) + "\n")
print(json.dumps(output, indent=2))
assert output["passed"]
