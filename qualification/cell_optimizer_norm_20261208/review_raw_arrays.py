"""Independent artifact-only checks; no model or test-module import."""

import hashlib
import json
import math
from pathlib import Path

import numpy as np

root = Path(__file__).resolve().parent
source = root / "cloud/originals/source"
results = source / "results"
verified = {}
for filename, base in (("INPUT_MANIFEST.json", source), ("results/OUTPUT_MANIFEST.json", results)):
    manifest = json.loads((source / filename).read_text())
    for entry in manifest["files"]:
        body = (base / entry["path"]).read_bytes()
        assert len(body) == entry["bytes"]
        assert hashlib.sha256(body).hexdigest() == entry["sha256"], entry["path"]
    verified[filename] = len(manifest["files"])

rows = []
totals = {"fit_attempts": 0, "fit_non_none_returns": 0, "observed_steps_delta": 0}
for variant in ("baseline", "candidate"):
    metadata = json.loads((results / variant / "worker.json").read_text())
    for key in totals:
        totals[key] += metadata["optimizer"][key]
    with np.load(results / variant / "adam_states.npz", allow_pickle=False) as stored:
        assert len(metadata["captures"]) == 18
        for item in metadata["captures"]:
            before = {name: stored[key] for name, key in item["before"]["arrays"].items()}
            after = {name: stored[key] for name, key in item["after"]["arrays"].items()}
            assert set(before) == set(after)
            assert all(np.isfinite(a).all() for a in after.values())
            same = all(before[name].tobytes() == after[name].tobytes() for name in before)
            step_delta = item["after"]["steps"] - item["before"]["steps"]
            label = item["case"]
            row = {"variant": variant, "kind": item["kind"], "case": label,
                   "step_delta": step_delta, "all_arrays_bitwise_equal": same,
                   "error": item["error"], "loss": item["loss"]}
            if label == "unknown_after_warmup":
                assert same and step_delta == 0 and item["loss"] == 0.0
                assert any(np.count_nonzero(a) for name, a in before.items() if name.startswith("m_"))
            elif label == "warmup_for_unknown":
                assert step_delta == 1 and not same and item["error"] is None
            elif variant == "baseline" and label == "large_finite":
                assert item["error"]["type"] == "FloatingPointError" and same and step_delta == 0
            elif variant == "baseline" and label == "tail_400":
                assert item["error"] is None and step_delta == 0 and same
                assert math.isclose(item["loss"], math.exp(-400), rel_tol=1e-13)
            else:
                assert step_delta == 1 and item["error"] is None
                effective = [float(x) / 0.1 for name, a in after.items() if name.startswith("m_") for x in a.flat]
                actual_norm = math.hypot(*effective)
                row["first_step_effective_gradient_norm"] = actual_norm
                if variant == "baseline" and label == "tiny_clip_ratio":
                    assert actual_norm == 0.0 and same
                elif variant == "baseline" and label == "small_norm_clip":
                    expected_old = math.sqrt(2) * math.exp(-math.log(1e20)) / (1 + math.exp(-math.log(1e20))) * 1e-9
                    assert math.isclose(actual_norm, expected_old, rel_tol=1e-13, abs_tol=0)
                    row["relative_to_requested_cap"] = actual_norm / item["clip"]
                elif label == "tail_400":
                    expected = math.exp(-400)
                    assert math.isclose(item["loss"], expected, rel_tol=1e-13)
                    np.testing.assert_allclose(after["m_by"], [-0.1 * expected, 0.1 * expected], rtol=1e-13, atol=0)
                    assert after["p_by"][1] < 0
                    row["by1_parameter_change"] = float(after["p_by"][1] - before["p_by"][1])
                else:
                    assert math.isclose(actual_norm, item["clip"], rel_tol=1e-13, abs_tol=0)
                    row["relative_to_requested_cap"] = actual_norm / item["clip"]
            rows.append(row)
    ci = json.loads((results / (variant + "-ci.json")).read_text())
    assert ci["before"] == ci["after"] and not ci["before"]["dirty"]
    log = (results / ci["log_file"]).read_bytes()
    assert hashlib.sha256(log).hexdigest() == ci["log_sha256"]
    if variant == "candidate":
        assert metadata["tests"]["methods_run"] == 26 and metadata["tests"]["error_subtests_or_methods"] == 1
        assert metadata["tests"]["failed_subtests_or_methods"] == 0
        assert b"ModuleNotFoundError: No module named 'hepta_cells.temporal_qualification'" in log
        assert ci["observed_passed_tests"] == 25 and ci["observed_failed_tests"] == 1

result = {"scope": "Independent raw-array and input/log identity review; no Model/test-module import or new training",
          "verified_files": verified, "capture_records_checked": len(rows),
          "model_calls_during_review": 0, "observed_total_v1_optimizer": totals,
          "new_regression_outcome": "12 old failing kernel/case combinations reproduced; all15 candidate kernel/case combinations pass, including 3 unknown-label positive controls",
          "whole_v1_campaign_passed": False,
          "remaining_gate_error": "Missing upstream dependency in cloud fixture, not a passing full26-method gate",
          "rows": rows}
(root / "ROOT_RAW_ARRAY_REVIEW.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
print(json.dumps({key: value for key, value in result.items() if key != "rows"}, indent=2))
