"""Single post-seal evaluation of selected heads; no fitting or reselection."""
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


def run():
    seal = checked_json({"path": str(ROOT / "SELECTION_SEAL.json"), "sha256": SEAL_SHA})
    assert seal["plan_sha256"] == PLAN_SHA and seal["test_arrays_read_before_seal"] == 0
    assert len(seal["selected"]) == seal["canonical_selected_heads"] == 207
    fit = checked_json(seal["fit_report"])
    assert fit["passed"] and fit["test_arrays_read"] == 0
    fit_rows = {r["key"]: r for r in fit["rows"]}
    for selection in seal["selected"]:
        row = fit_rows[selection["key"]]
        method = selection["method"]
        eligible = [c for c in row["candidates"] if c["method"] == method and c["eligible"]]
        independent_winner = min(eligible, key=lambda c: (-c["validation"]["correct"], -c["validation"]["macro_f1"],
                                                         c["weight_frobenius_norm"], c["menu_index"]))
        assert independent_winner["id"] == selection["candidate_id"] == row["selected"][method]
        assert selection["candidate_arrays"] == row["candidate_arrays"]
    inputs = checked_json(seal["test_inputs"])
    assert inputs["plan_sha256"] == PLAN_SHA and len(inputs["rows"]) == 69
    assert inputs["aliases"] == seal["aliases"]
    # Exclusive marker precedes the first test array read. A failed or unknown run
    # is not silently repeated; this marker preserves the one-evaluation record.
    marker = write_json(ROOT / "TEST_OPENED.json", {"schema": "frozen_readout_test_open_v1",
        "plan_sha256": PLAN_SHA, "selection_seal_sha256": SEAL_SHA,
        "fit_report_sha256": seal["fit_report"]["sha256"], "unix_time_ns": time.time_ns()})
    test_y, test_ids = read_array(inputs["test_labels"]), read_array(inputs["test_ids"])
    assert test_y.shape == (550,) and len(set(test_ids.tolist())) == 550
    assert np.all((test_y >= 0) & (test_y < common.K))
    prior_inputs = checked_json(seal["fit_inputs"])
    fit_ids = read_array(prior_inputs["rows"][0]["fit_ids"])
    validation_ids = read_array(prior_inputs["validation_ids"])
    assert not set(test_ids.tolist()).intersection(fit_ids.tolist())
    assert not set(test_ids.tolist()).intersection(validation_ids.tolist())
    output_rows = []
    predictions_by_key = {}
    score_dir = ROOT / "test_arrays"
    score_dir.mkdir(mode=0o700)
    classification_pairs = []
    affine_seconds = serialization_seconds = 0.0
    for index, row in enumerate(inputs["rows"]):
        deadline(START, plan["test_wall_cap_seconds"])
        X = read_array(row["test_features"])
        assert X.shape == (550, row["dimension"]) and X.dtype == np.float64
        fitted = fit_rows[row["key"]]
        pin = fitted["candidate_arrays"]
        raw = Path(pin["path"]).read_bytes()
        assert sha(raw) == pin["sha256"] and len(raw) == pin["bytes"]
        saved = np.load(io.BytesIO(raw), allow_pickle=False)
        score_arrays = {}
        current_rows = []
        method_predictions = {}
        for method in ("ridge", "lda", "ce"):
            selected = fitted["selected"][method]
            W, b = saved[selected + "_W"], saved[selected + "_b"]
            assert W.shape == (row["dimension"], common.K) and b.shape == (common.K,)
            assert np.isfinite(W).all() and np.isfinite(b).all()
            before = time.perf_counter()
            score = X @ W + b
            calculated = metrics(score, test_y)
            prediction = score.argmax(1)
            affine_seconds += time.perf_counter() - before
            score_arrays[method + "_scores"], score_arrays[method + "_predictions"] = score, prediction
            method_predictions[method] = prediction
            chosen = next(c for c in fitted["candidates"] if c["id"] == selected)
            current_rows.append({**{k: row[k] for k in ("key", "seed", "arm", "mode", "dimension")},
                "method": method, "candidate_id": selected, "parameter": chosen["parameter"],
                "test": calculated, "validation": chosen["validation"], "training": chosen["training"],
                "weight_frobenius_norm": chosen["weight_frobenius_norm"], "alias_of": None})
        saved.close()
        before = time.perf_counter()
        buffer = io.BytesIO()
        np.savez(buffer, **score_arrays)
        score_pin = write_new(score_dir / (row["key"].replace("/", "__") + ".npz"), buffer.getvalue())
        serialization_seconds += time.perf_counter() - before
        for evaluated in current_rows:
            evaluated["score_arrays"] = score_pin
            output_rows.append(evaluated)
        predictions_by_key[row["key"]] = method_predictions
        for first, second in (("ridge", "ce"), ("lda", "ce"), ("lda", "ridge")):
            a, b = method_predictions[first] == test_y, method_predictions[second] == test_y
            classification_pairs.append({"key": row["key"], "first": first, "second": second,
                "both_correct": int((a & b).sum()), "first_only_correct": int((a & ~b).sum()),
                "second_only_correct": int((~a & b).sum()), "both_wrong": int((~a & ~b).sum()),
                "prediction_disagreements": int((method_predictions[first] != method_predictions[second]).sum())})
        print(json.dumps({"phase": "test", "completed_representations": index + 1, "of": 69,
                          "wall_seconds": time.perf_counter() - START}), flush=True)
    assert len(output_rows) == 207
    canonical_rows = {(r["key"], r["method"]): r for r in output_rows}
    for alias in inputs["aliases"]:
        for method in ("ridge", "lda", "ce"):
            original = canonical_rows[alias["alias_of"], method]
            output_rows.append({**original, **alias, "method": method})
    assert len(output_rows) == 216 and len({(r["key"], r["method"]) for r in output_rows}) == 216
    grouped = collections.defaultdict(list)
    for row in output_rows:
        grouped[row["arm"], row["mode"], row["method"]].append(row)
    summary = []
    for (arm, mode, method), rows in sorted(grouped.items()):
        assert sorted(r["seed"] for r in rows) == plan["seeds"]
        summary.append({"arm": arm, "mode": mode, "method": method,
            "accuracy_mean": statistics.mean(r["test"]["accuracy"] for r in rows),
            "accuracy_sample_sd": statistics.stdev(r["test"]["accuracy"] for r in rows),
            "macro_f1_mean": statistics.mean(r["test"]["macro_f1"] for r in rows),
            "nll_mean": statistics.mean(r["test"]["nll"] for r in rows),
            "brier_mean": statistics.mean(r["test"]["brier"] for r in rows),
            "seed_rows": [{"seed": r["seed"], "candidate_id": r["candidate_id"], "parameter": r["parameter"],
                           "correct": r["test"]["correct"], "accuracy": r["test"]["accuracy"],
                           "macro_f1": r["test"]["macro_f1"]} for r in rows]})
    deadline(START, plan["test_wall_cap_seconds"])
    result = {"schema": "frozen_readout_test_result_v1", "status": "COMPLETE", "passed": True,
        "plan_sha256": PLAN_SHA, "selection_seal_sha256": SEAL_SHA, "test_open_marker": marker,
        "fit_report": seal["fit_report"], "test_inputs": seal["test_inputs"],
        "logical_selected_heads": 216, "canonical_selected_heads": 207, "rows": output_rows,
        "summary": summary, "classification_pairs": classification_pairs,
        "historically_exposed_test": True, "fresh_blind_claimed": False,
        "affine_applications": 207, "encoder_calls": 0, "fit_calls": 0, "gradient_calls": 0,
        "affine_and_metric_seconds": affine_seconds, "score_serialization_seconds": serialization_seconds,
        "wall_seconds_before_result_serialization": time.perf_counter() - START,
        "cpu_seconds_before_result_serialization": time.process_time() - CPU_START,
        "array_reads": common.ARRAY_READS}
    result_pin = write_json(ROOT / "TEST_RESULT.json", result)
    receipt = {"schema": "frozen_readout_test_execution_receipt_v1", "status": "succeeded", "passed": True,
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
    failure = {"schema": "frozen_readout_test_failure_v1", "status": "failed", "plan_sha256": PLAN_SHA,
               "selection_seal_sha256": SEAL_SHA, "error_type": type(error).__name__, "error": str(error),
               "wall_seconds": time.perf_counter() - START, "no_automatic_rerun": True}
    write_json(ROOT / "TEST_FAILURE.json", failure)
    print(json.dumps(failure), flush=True)
    raise
