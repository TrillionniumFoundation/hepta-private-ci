"""Independent real-parameter byte review; no fitting, Actor or test worlds."""
from pathlib import Path
from fractions import Fraction as F
import gzip
import hashlib
import importlib.util
import json
import math
import struct
import sys
import time

import numpy as np

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "checkpoint_edit_snapshot.py"
MODEL = Path("/workspace/scratch/e04463665915/neuron_audit/ls159_v2_prepared/MODEL.private.json.gz")


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def word(value):
    return struct.pack("<d", float(value)).hex()


def read_words(model):
    result = []
    for row in range(3):
        for column in range(48):
            result.append((float(model["network"]["w2"][row][column]), ("network", "w2", row, column)))
        result.append((float(model["network"]["b2"][row]), ("network", "b2", row)))
    return result


def check_protected(before, after, permitted, path=()):
    """Compare every JSON leaf, using exact binary64 bytes for float leaves."""
    if path in permitted:
        return 0
    assert type(before) is type(after), path
    if isinstance(before, dict):
        assert set(before) == set(after), path
        return sum(check_protected(value, after[key], permitted, path + (key,)) for key, value in before.items())
    if isinstance(before, list):
        assert len(before) == len(after), path
        return sum(check_protected(a, b, permitted, path + (i,)) for i, (a, b) in enumerate(zip(before, after)))
    if isinstance(before, float):
        assert word(before) == word(after), path
    else:
        assert before == after, path
    return 1


def main():
    started, cpu = time.monotonic(), time.process_time()
    sys.dont_write_bytecode = True
    source_raw, raw = SOURCE.read_bytes(), MODEL.read_bytes()
    assert pin(source_raw)["sha256"] == "c619d468b039f6e2717a570d661828729a8a18e0c2f2a9b4464693c9ef699a66"
    assert pin(raw) == {"bytes": 161922, "sha256": "5eb60cd9e3199b635e73f720cd9aa96d68ff0f1dec38460e14904f98aaca76e5"}
    spec = importlib.util.spec_from_file_location("independent_edit_snapshot", SOURCE)
    edit = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(edit)
    base = json.loads(gzip.decompress(raw))
    assert "nominal_raw" not in base
    words = read_words(base)
    assert len(words) == 147
    coordinates = {path for _, path in words}
    results = []
    for sign in (1.0, -1.0):
        delta = np.full((3, 49), math.copysign(0.0, sign))
        output, receipt = edit.apply(raw, delta, F(1, 2))
        assert output == raw and receipt["mode"] == "identity_noop"
        assert receipt["changed_saved_coordinates"] == 0 and F(receipt["actual_norm_squared"]) == 0
        assert edit.restore(output, raw, receipt) == raw
        results.append({"case": "positive_zero" if sign > 0 else "negative_zero", "passed": True})

    delta = np.asarray([(-1 if i % 2 else 1) * (1 + i % 17) * 2.0 ** -18 for i in range(147)], dtype=np.float64).reshape(3, 49)
    output, receipt = edit.apply(raw, delta, F(1, 2))
    after = json.loads(gzip.decompress(output))
    edited_words = read_words(after)
    exact_differences, changed = [], 0
    for (old, path), (new, newpath), request in zip(words, edited_words, delta.flat):
        assert path == newpath
        # Fraction -> float performs the independent rational-to-binary64
        # conversion, rather than using NumPy's addition as its own oracle.
        expected = float(F(old) + F(float(request)))
        assert word(new) == word(expected), path
        changed += word(new) != word(old)
        exact_differences.append(F(new) - F(old))
    squared = sum((d * d for d in exact_differences), F(0))
    assert changed == receipt["changed_saved_coordinates"] == 147
    assert squared == F(receipt["actual_norm_squared"]) <= F(1, 4)
    protected_leaves = check_protected(base, after, coordinates)
    assert edit.restore(output, raw, receipt) == raw
    results.append({"case": "all_147_coordinates", "passed": True, "changed_saved_coordinates": changed,
                    "protected_json_leaves_compared": protected_leaves,
                    "actual_norm_squared": str(squared), "full_before_blob_restore": True})

    tie_cases = []
    for index in (0, 48, 49, 97, 98, 146):
        old, path = words[index]
        assert old != 0.0
        request = math.ulp(old) / 2.0
        proposal = np.zeros((3, 49))
        proposal.flat[index] = request
        saved, result = edit.apply(raw, proposal, F(1, 2))
        new = read_words(json.loads(gzip.decompress(saved)))[index][0]
        expected = float(F(old) + F(request))
        assert word(new) == word(expected)
        tie_cases.append({"coordinate": list(path), "old_bits_le": word(old), "delta_bits_le": word(request),
                          "new_bits_le": word(new), "mode": result["mode"]})
    results.append({"case": "six_real_half_ulp_rounds", "passed": True, "rows": tie_cases})

    tiny = np.zeros((3, 49))
    tiny[0, 48] = 2.0 ** -200
    saved, tiny_receipt = edit.apply(raw, tiny, F(1, 2))
    assert saved == raw and tiny_receipt["mode"] == "rounded_no_parameter_change"
    results.append({"case": "nonzero_request_absorbed_by_rounding", "passed": True,
                    "actual_norm_squared": tiny_receipt["actual_norm_squared"],
                    "requested_norm_squared": tiny_receipt["requested_norm_squared"]})

    inverse_example = budget_example = None
    for i, (old, path) in enumerate(words):
        request = 0.3
        new = float(F(old) + F(request))
        subtracted = float(F(new) - F(request))
        actual = F(new) - F(old)
        if inverse_example is None and word(subtracted) != word(old):
            proposal = np.zeros((3, 49))
            proposal.flat[i] = request
            saved, record = edit.apply(raw, proposal, F(1, 2))
            assert word(read_words(json.loads(gzip.decompress(saved)))[i][0]) == word(new)
            assert edit.restore(saved, raw, record) == raw
            inverse_example = {"coordinate": list(path), "old_bits_le": word(old), "after_bits_le": word(new),
                               "naive_subtract_bits_le": word(subtracted), "delta": str(F(request)),
                               "saved_before_blob_restore_exact": True}
        if budget_example is None and actual > F(request):
            proposal = np.zeros((3, 49))
            proposal.flat[i] = request
            try:
                edit.apply(raw, proposal, F(request))
            except edit.BudgetError:
                pass
            else:
                raise AssertionError("actual saved-word radius crossing was not rejected")
            budget_example = {"coordinate": list(path), "planned_delta": str(F(request)), "radius": str(F(request)),
                              "actual_delta": str(actual), "actual_squared_excess": str(actual * actual - F(request) ** 2),
                              "correctly_rejected": True}
        if inverse_example is not None and budget_example is not None:
            break
    assert inverse_example is not None and budget_example is not None
    results.append({"case": "real_parameter_naive_inverse_counterexample", "passed": True, **inverse_example})
    results.append({"case": "real_parameter_planned_vs_saved_budget_counterexample", "passed": True, **budget_example})

    refusals = {}
    for label, current, before in (("changed_current", output + b"\0", raw), ("changed_before", output, raw + b"\0")):
        try:
            edit.restore(current, before, receipt)
        except ValueError:
            refusals[label] = True
        else:
            raise AssertionError("stale restore identity accepted: " + label)
    assert MODEL.read_bytes() == raw
    assert SOURCE.read_bytes() == source_raw
    report = {"schema": "hepta.head147.independent-real-parameter-review.v1", "passed": True,
              "edit_source": pin(source_raw), "input_model": pin(raw), "nominal_raw_present": False,
              "review_script": pin(Path(__file__).read_bytes()), "cases": results, "restore_refusals": refusals,
              "source_checkpoint_unchanged": True, "parameter_fit_calls": 0, "Actor_prediction_calls": 0,
              "test_records_read": False, "new_world_samples": 0, "new_candidates_for_scientific_selection": 0,
              "scope": "functional and numeric review on a frozen fit-only E6 model; no model-quality evaluation or v3 execution",
              "python": sys.version.split()[0], "numpy": np.__version__, "optimize_flag": sys.flags.optimize,
              "CPU_seconds": time.process_time() - cpu, "wall_seconds": time.monotonic() - started}
    (ROOT / "REAL_PARAMETER_REVIEW.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    print(json.dumps({k: report[k] for k in ("passed", "Actor_prediction_calls", "parameter_fit_calls", "CPU_seconds")}))


if __name__ == "__main__":
    main()
