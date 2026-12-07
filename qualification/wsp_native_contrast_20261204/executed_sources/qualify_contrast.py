"""Qualify every fixed source head; no labels, encoder calls, or optimization."""
import time
START, CPU_START = time.perf_counter(), time.process_time()
import io
import json
from pathlib import Path
import platform
import sys
import contrast_common as common
from contrast_common import (checked_bytes, checked_json, load_feature, load_plan, write_new,
                             json_bytes, array_manifest, deadline, sha)
import numpy as np

ROOT = Path(sys.argv[1])
PLAN_SHA = sys.argv[2]
plan = load_plan(ROOT, PLAN_SHA)


def run():
    inputs = {name: checked_json(pin) for name, pin in plan["inputs"].items()}
    v1seal, v2seal = inputs["v1_seal"], inputs["v2_seal"]
    assert v1seal["fit_report"] == plan["inputs"]["v1_fit"]
    assert v2seal["fit_report"] == plan["inputs"]["v2_fit"]
    assert v1seal["fit_inputs"] == v2seal["fit_inputs"] == plan["inputs"]["fit_inputs"]
    assert v1seal["test_inputs"] == v2seal["test_inputs"] == plan["inputs"]["test_inputs"]
    source_seals = {(r["key"], r["method"]): r for r in v1seal["selected"]}
    continued_seals = {(r["key"], r["role"]): r for r in v2seal["selected"]}
    previous = {r["key"]: r for r in inputs["v1_fit"]["rows"]}
    continued = {r["key"]: r for r in inputs["v2_fit"]["rows"]}
    test_features = {r["key"]: r["test_features"] for r in inputs["test_inputs"]["rows"]}
    old_test = {(r["key"], r["method"]): r for r in inputs["v1_test"]["rows"] if r["alias_of"] is None}
    new_test = {r["key"]: r for r in inputs["v2_test"]["rows"]
                if r["role"] == "primary" and r["alias_of"] is None}
    native = [r for r in inputs["fit_inputs"]["rows"] if r["mode"] == "native"]
    assert len(native) == 36 and len({r["key"] for r in native}) == 36
    assert sorted({r["seed"] for r in native}) == plan["seeds"]
    models = ROOT / "compiled_models"
    models.mkdir(mode=0o700)
    opened = write_new(ROOT / "MATERIALIZATION_OPENED.json", json_bytes({
        "schema": "native_contrast_opened_v1", "plan_sha256": PLAN_SHA, "unix_time_ns": time.time_ns()}))
    outputs = []
    compile_seconds = application_seconds = exact_check_seconds = 0.0
    for representation in native:
        key = representation["key"]
        feature_pins = {"fit": representation["fit_features"],
                        "validation": representation["validation_features"], "test": test_features[key]}
        features = {split: load_feature(pin) for split, pin in feature_pins.items()}
        assert {split: len(X) for split, X in features.items()} == plan["split_counts"]
        for method in plan["methods"]:
            deadline(START, plan["wall_cap_seconds"])
            sealed = continued_seals[key, "primary"] if method == "ce" else source_seals[key, method]
            candidate_id = sealed["candidate_id"]
            assert previous[key]["selected"][method] == candidate_id
            fitted = continued[key] if method == "ce" else previous[key]
            assert fitted["candidate_arrays"] == sealed["candidate_arrays"]
            if method == "ce":
                assert fitted["primary_fixed_v1_selection"] == candidate_id
            source_archive = np.load(io.BytesIO(checked_bytes(sealed["candidate_arrays"])), allow_pickle=False)
            W, b = source_archive[candidate_id + "_W"], source_archive[candidate_id + "_b"]
            source_archive.close()
            before = time.perf_counter()
            compiled = common.compile_head(W, b)
            buffer = io.BytesIO()
            np.savez(buffer, **compiled)
            model_pin = write_new(models / (key.replace("/", "__") + "__" + method + ".npz"), buffer.getvalue())
            with np.load(io.BytesIO(checked_bytes(model_pin)), allow_pickle=False) as materialized:
                actual = {name: materialized[name] for name in materialized.files}
            assert {k: array_manifest(v) for k, v in actual.items()} == {k: array_manifest(v) for k, v in compiled.items()}
            compile_seconds += time.perf_counter() - before
            record = {k: representation[k] for k in ("key", "seed", "arm", "dimension", "mode")}
            record.update({"method": method, "candidate_id": candidate_id,
                "source_archive": sealed["candidate_arrays"], "compiled_archive": model_pin,
                "source_weight": array_manifest(W), "source_bias": array_manifest(b),
                "compiled_arrays": {k: array_manifest(v) for k, v in actual.items()},
                "feature_pins": feature_pins, "splits": []})
            for split, X in features.items():
                deadline(START, plan["wall_cap_seconds"])
                before = time.perf_counter()
                scores, probabilities = common.applications(X, actual)
                application_seconds += time.perf_counter() - before
                if split == "test":
                    previous_score = new_test[key] if method == "ce" else old_test[key, method]
                    assert previous_score["candidate_id"] == candidate_id
                    score_name = candidate_id + "_scores" if method == "ce" else method + "_scores"
                    with np.load(io.BytesIO(checked_bytes(previous_score["score_arrays"])), allow_pickle=False) as source_score:
                        assert array_manifest(source_score[score_name]) == array_manifest(scores["full64"])
                    record["source_test_score_archive"] = previous_score["score_arrays"]
                    record["source_test_score_key"] = score_name
                before = time.perf_counter()
                traces = {name: common.exact_trace(scores[name]) for name in common.PATHS}
                comparisons = [common.compare(candidate, baseline, probabilities, traces,
                    10 ** (10 if candidate.endswith("f64") else 4)) for candidate, baseline in common.PAIRS]
                exact_check_seconds += time.perf_counter() - before
                record["splits"].append({"split": split, "rows": len(X),
                    "scores": {name: array_manifest(scores[name]) for name in common.PATHS},
                    "probabilities": {name: array_manifest(probabilities[name]) for name in common.PATHS},
                    "comparisons": comparisons})
            outputs.append(record)
        print(json.dumps({"phase": "materialization", "completed_heads": len(outputs),
                          "wall_seconds": time.perf_counter() - START}), flush=True)
    assert len(outputs) == 108
    comparisons = [c for r in outputs for s in r["splits"] for c in s["comparisons"]]
    assert len(comparisons) == 3564
    deadline(START, plan["wall_cap_seconds"])
    result = {"schema": "native_contrast_materialization_v1", "status": "COMPLETE",
        "passed": all(c["passed"] for c in comparisons), "plan_sha256": PLAN_SHA,
        "executed_sources": plan["executed_sources"], "inputs": plan["inputs"], "open_marker": opened,
        "heads": 108, "head_split_endpoints": 324, "comparisons": 3564,
        "comparison_row_count": sum(c["rows"] for c in comparisons),
        "failed_comparisons": sum(not c["passed"] for c in comparisons),
        "argmax_disagreements": sum(c["argmax_disagreements"] for c in comparisons),
        "margin_certified_rows": sum(c["margin_certified_rows"] for c in comparisons),
        "margin_inconclusive_rows": sum(c["margin_inconclusive_rows"] for c in comparisons),
        "rows": outputs, "read_files": common.READS,
        "compile_serialize_reload_seconds": compile_seconds, "application_seconds": application_seconds,
        "exact_check_seconds": exact_check_seconds,
        "wall_seconds_before_result_serialization": time.perf_counter() - START,
        "cpu_seconds_before_result_serialization": time.process_time() - CPU_START,
        "runtime": {"python": platform.python_version(), "numpy": np.__version__, "machine": platform.machine()},
        "labels_arrays_read": 0, "encoder_calls": 0, "fit_calls": 0, "gradient_calls": 0,
        "new_selection_calls": 0, "fresh_blind_claimed": False,
        "universal_floating_point_proof": False, "production_admission": False}
    result_pin = write_new(ROOT / "RESULT.json", json_bytes(result))
    receipt = {"schema": "native_contrast_execution_receipt_v1", "status": "succeeded",
        "plan_sha256": PLAN_SHA, "result": result_pin, "qualification_passed": result["passed"],
        "wall_seconds_through_result_serialization": time.perf_counter() - START,
        "cpu_seconds_through_result_serialization": time.process_time() - CPU_START}
    receipt_pin = write_new(ROOT / "EXECUTION_RECEIPT.json", json_bytes(receipt))
    print(json.dumps({"phase": "terminal", **receipt, "receipt": receipt_pin}), flush=True)


try:
    run()
except BaseException as error:
    failure = {"schema": "native_contrast_failure_v1", "status": "failed", "plan_sha256": PLAN_SHA,
        "error_type": type(error).__name__, "error": str(error), "wall_seconds": time.perf_counter() - START,
        "no_automatic_rerun": True}
    write_new(ROOT / "FAILURE.json", json_bytes(failure))
    print(json.dumps(failure), flush=True)
    raise
