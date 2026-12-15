"""Post-seal primary fixed-lambda and secondary validation-selected evaluation."""
import time
START = time.perf_counter()
CPU_START = time.process_time()
import sys
import io
import json
from pathlib import Path
import collections
import statistics
import readout_common as common
from readout_common import checked_json, deadline, load_plan, metrics, read_array, sha, write_json, write_new
import numpy as np

ROOT = Path(sys.argv[1])
PLAN_SHA, SEAL_SHA = sys.argv[2:4]
plan = load_plan(ROOT, PLAN_SHA)


def pinned_npz(pin):
    raw = Path(pin["path"]).read_bytes()
    assert len(raw) == pin["bytes"] and sha(raw) == pin["sha256"]
    return np.load(io.BytesIO(raw), allow_pickle=False)


def run():
    seal = checked_json({"path": str(ROOT / "SELECTION_SEAL.json"), "sha256": SEAL_SHA})
    assert seal["plan_sha256"] == PLAN_SHA and seal["test_arrays_read_before_seal"] == 0
    fit = checked_json(seal["fit_report"])
    assert fit["passed"] and fit["test_arrays_read"] == 0
    previous_fit = checked_json(plan["v1_inputs"]["fit_result"])
    prior_fit_rows = {r["key"]: r for r in previous_fit["rows"]}
    fitted = {r["key"]: r for r in fit["rows"]}
    sealed = {(r["key"], r["role"]): r for r in seal["selected"]}
    assert len(fitted) == 69 and len(sealed) == 138
    for key, row in fitted.items():
        primary = prior_fit_rows[key]["selected"]["ce"]
        secondary = min(row["candidates"], key=lambda c: (-c["validation"]["correct"], -c["validation"]["macro_f1"],
                                                         c["weight_frobenius_norm"], c["menu_index"]))["id"]
        assert primary == row["primary_fixed_v1_selection"] == sealed[key, "primary"]["candidate_id"]
        assert secondary == row["secondary_validation_selection"] == sealed[key, "secondary"]["candidate_id"]
        assert sealed[key, "primary"]["candidate_arrays"] == sealed[key, "secondary"]["candidate_arrays"] == row["candidate_arrays"]
    inputs = checked_json(seal["test_inputs"])
    marker = write_json(ROOT / "TEST_OPENED.json", {"schema": "frozen_readout_ce_continuation_test_open_v2",
        "plan_sha256": PLAN_SHA, "selection_seal_sha256": SEAL_SHA, "unix_time_ns": time.time_ns()})
    previous_test = checked_json(seal["v1_test_result"])
    prior_test_rows = {(r["key"], r["method"]): r for r in previous_test["rows"]}
    y, test_ids = read_array(inputs["test_labels"]), read_array(inputs["test_ids"])
    assert y.shape == (550,) and len(set(test_ids.tolist())) == 550
    assert np.all((y >= 0) & (y < common.K))
    score_directory = ROOT / "test_arrays"
    score_directory.mkdir(mode=0o700)
    output_rows = []
    unique_heads = 0
    affine_seconds = serialization_seconds = 0.0
    for index, description in enumerate(inputs["rows"]):
        deadline(START, plan["test_wall_cap_seconds"])
        key = description["key"]
        row = fitted[key]
        X = read_array(description["test_features"])
        assert X.shape == (550, row["dimension"])
        weights = pinned_npz(row["candidate_arrays"])
        chosen_ids = sorted({sealed[key, role]["candidate_id"] for role in ("primary", "secondary")})
        computed = {}
        score_arrays = {}
        for selected in chosen_ids:
            W, b = weights[selected + "_W"], weights[selected + "_b"]
            before = time.perf_counter()
            scores = X @ W + b
            computed[selected] = metrics(scores, y)
            score_arrays[selected + "_scores"] = scores
            score_arrays[selected + "_predictions"] = scores.argmax(axis=1)
            affine_seconds += time.perf_counter() - before
            unique_heads += 1
        weights.close()
        before = time.perf_counter()
        buffer = io.BytesIO()
        np.savez(buffer, **score_arrays)
        score_pin = write_new(score_directory / (key.replace("/", "__") + ".npz"), buffer.getvalue())
        serialization_seconds += time.perf_counter() - before
        old_ce = prior_test_rows[key, "ce"]
        old_scores = pinned_npz(old_ce["score_arrays"])
        old_prediction = old_scores["ce_predictions"]
        assert old_prediction.shape == y.shape and np.array_equal(old_prediction, old_scores["ce_scores"].argmax(axis=1))
        old_scores.close()
        for role in ("primary", "secondary"):
            selected = sealed[key, role]["candidate_id"]
            candidate = next(c for c in row["candidates"] if c["id"] == selected)
            prediction = score_arrays[selected + "_predictions"]
            old_correct, new_correct = old_prediction == y, prediction == y
            record = {k: row[k] for k in ("key", "seed", "arm", "mode", "dimension")}
            record.update({"role": role, "method": "ce", "candidate_id": selected,
                "parameter": candidate["parameter"], "test": computed[selected],
                "training": candidate["training"], "validation": candidate["validation"],
                "v1_selected_candidate_id": old_ce["candidate_id"], "v1_ce_test": old_ce["test"],
                "v1_ridge_test": prior_test_rows[key, "ridge"]["test"],
                "v1_lda_test": prior_test_rows[key, "lda"]["test"],
                "fixed_v1_lambda": selected == old_ce["candidate_id"],
                "accuracy_delta_vs_v1_ce": computed[selected]["accuracy"] - old_ce["test"]["accuracy"],
                "paired_vs_v1_ce": {"both_correct": int((old_correct & new_correct).sum()),
                    "new_only_correct": int((~old_correct & new_correct).sum()),
                    "old_only_correct": int((old_correct & ~new_correct).sum()),
                    "both_wrong": int((~old_correct & ~new_correct).sum()),
                    "prediction_disagreements": int((old_prediction != prediction).sum())},
                "score_arrays": score_pin, "alias_of": None,
                "continued_parameters_adopted": candidate["continued_parameters_adopted"]})
            if role == "primary":
                assert record["fixed_v1_lambda"]
            output_rows.append(record)
        print(json.dumps({"phase": "test", "completed_representations": index + 1,
                          "unique_heads_evaluated": unique_heads, "wall_seconds": time.perf_counter() - START}), flush=True)
    assert len(output_rows) == 138
    canonical = {(r["key"], r["role"]): r for r in output_rows}
    for alias in seal["aliases"]:
        for role in ("primary", "secondary"):
            output_rows.append({**canonical[alias["alias_of"], role], **alias, "role": role})
    assert len(output_rows) == 144
    groups = collections.defaultdict(list)
    for row in output_rows:
        groups[row["arm"], row["mode"], row["role"]].append(row)
    summary = []
    for (arm, mode, role), rows in sorted(groups.items()):
        assert sorted(r["seed"] for r in rows) == plan["seeds"]
        summary.append({"arm": arm, "mode": mode, "role": role,
            "accuracy_mean": statistics.mean(r["test"]["accuracy"] for r in rows),
            "accuracy_sample_sd": statistics.stdev(r["test"]["accuracy"] for r in rows),
            "macro_f1_mean": statistics.mean(r["test"]["macro_f1"] for r in rows),
            "nll_mean": statistics.mean(r["test"]["nll"] for r in rows),
            "brier_mean": statistics.mean(r["test"]["brier"] for r in rows),
            "v1_ce_accuracy_mean": statistics.mean(r["v1_ce_test"]["accuracy"] for r in rows),
            "v1_ridge_accuracy_mean": statistics.mean(r["v1_ridge_test"]["accuracy"] for r in rows),
            "v1_lda_accuracy_mean": statistics.mean(r["v1_lda_test"]["accuracy"] for r in rows),
            "accuracy_delta_vs_v1_ce_mean": statistics.mean(r["accuracy_delta_vs_v1_ce"] for r in rows),
            "seed_rows": [{"seed": r["seed"], "candidate_id": r["candidate_id"], "parameter": r["parameter"],
                           "correct": r["test"]["correct"], "accuracy": r["test"]["accuracy"],
                           "fixed_v1_lambda": r["fixed_v1_lambda"]} for r in rows]})
    deadline(START, plan["test_wall_cap_seconds"])
    result = {"schema": "frozen_readout_ce_continuation_test_v2", "passed": True, "status": "COMPLETE",
        "plan_sha256": PLAN_SHA, "selection_seal_sha256": SEAL_SHA, "test_open_marker": marker,
        "fit_report": seal["fit_report"], "v1_test_result": seal["v1_test_result"], "test_inputs": seal["test_inputs"],
        "rows": output_rows, "summary": summary, "logical_rows": 144, "canonical_role_rows": 138,
        "distinct_selected_heads_evaluated": unique_heads, "affine_applications": unique_heads,
        "encoder_calls": 0, "fit_calls": 0, "gradient_calls": 0, "fresh_blind_claimed": False,
        "affine_and_metric_seconds": affine_seconds, "score_serialization_seconds": serialization_seconds,
        "wall_seconds_before_result_serialization": time.perf_counter() - START,
        "cpu_seconds_before_result_serialization": time.process_time() - CPU_START, "array_reads": common.ARRAY_READS}
    result_pin = write_json(ROOT / "TEST_RESULT.json", result)
    receipt = {"schema": "frozen_readout_ce_continuation_test_receipt_v2", "passed": True, "status": "succeeded",
        "plan_sha256": PLAN_SHA, "selection_seal_sha256": SEAL_SHA, "test_result": result_pin,
        "wall_seconds_through_result_serialization": time.perf_counter() - START,
        "cpu_seconds_through_result_serialization": time.process_time() - CPU_START,
        "encoder_calls": 0, "fit_calls": 0, "gradient_calls": 0}
    receipt_pin = write_json(ROOT / "TEST_EXECUTION_RECEIPT.json", receipt)
    print(json.dumps({"phase": "test_terminal", "status": "succeeded", "receipt": receipt_pin,
                      "test_result": result_pin, "wall_seconds": time.perf_counter() - START}), flush=True)


try:
    run()
except BaseException as error:
    failure = {"schema": "frozen_readout_ce_continuation_test_failure_v2", "status": "failed", "plan_sha256": PLAN_SHA,
        "selection_seal_sha256": SEAL_SHA, "error_type": type(error).__name__, "error": str(error),
        "wall_seconds": time.perf_counter() - START, "no_automatic_rerun": True}
    write_json(ROOT / "TEST_FAILURE.json", failure)
    print(json.dumps(failure), flush=True)
    raise
