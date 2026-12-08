"""Evaluate every sealed candidate once, without selection or refitting."""
import time
START = time.perf_counter()
CPU_START = time.process_time()
import collections
import io
import json
from pathlib import Path
import sys
import readout_common as common
from readout_common import checked_json, deadline, metrics, read_array, sha, write_json, write_new
from compile_heads import archive, read_plan
import numpy as np


def run(root, plan_sha, seal_sha):
    plan = read_plan(root, plan_sha)
    seal = checked_json({"path": str(root / "CANDIDATE_SEAL.json"), "sha256": seal_sha})
    assert seal["test_arrays_read_before_seal"] == 0 and seal["plan_sha256"] == plan_sha
    fit = checked_json(seal["fit_report"])
    assert fit["passed"] and fit["test_arrays_read"] == 0 and fit["candidate_count"] == 720
    inputs = checked_json(seal["test_inputs"])
    input_rows = {row["key"]: row for row in inputs["rows"]}
    marker = write_json(root / "TEST_OPENED.json", {"plan_sha256": plan_sha,
        "candidate_seal_sha256": seal_sha, "created_unix_ns": time.time_ns()})
    y, ids = read_array(inputs["test_labels"]), read_array(inputs["test_ids"])
    assert y.shape == (550,) and len(set(ids.tolist())) == 550 and np.all((y >= 0) & (y < 12))
    prior_inputs = checked_json(fit["source_inputs"]["fit_inputs"])
    train_ids = read_array(prior_inputs["rows"][0]["fit_ids"])
    validation_ids = read_array(prior_inputs["validation_ids"])
    assert not set(ids.tolist()).intersection(train_ids.tolist())
    assert not set(ids.tolist()).intersection(validation_ids.tolist())
    target = root / "test_arrays"
    target.mkdir(mode=0o700)
    results, pairs = [], []
    for index, row in enumerate(fit["rows"]):
        deadline(START, plan["test_wall_cap_seconds"])
        X = read_array(input_rows[row["key"]]["test_features"])
        assert X.shape == (550, row["dimension"]) and X.dtype == np.float64
        saved = archive(row["candidate_arrays"])
        arrays, evaluated, predictions = {}, [], {}
        for item in row["references"] + row["candidates"]:
            name = item["id"]
            W, b = saved[name + "_W"], saved[name + "_b"]
            assert np.isfinite(W).all() and np.isfinite(b).all()
            if "rank" in item:
                left, right = saved[name + "_left"], saved[name + "_right"]
                parent = np.zeros_like(W) if item["family"] == "replacement" else saved["original_W"]
                assert np.allclose(parent + left @ right, W, atol=1e-12, rtol=1e-12)
            scores = X @ W + b
            predictions[name] = scores.argmax(1)
            arrays[name + "_scores"], arrays[name + "_predictions"] = scores, predictions[name]
            evaluated.append({**item, "test": metrics(scores, y)})
        saved.close()
        for family in plan["families"]:
            for rank in plan["ranks"]:
                p = predictions[f"{family}_data_metric_r{rank}"]
                q = predictions[f"{family}_weight_svd_r{rank}"]
                pc, qc = p == y, q == y
                pairs.append({"key": row["key"], "family": family, "rank": rank,
                    "metric_only_correct": int((pc & ~qc).sum()),
                    "weight_only_correct": int((~pc & qc).sum()),
                    "both_correct": int((pc & qc).sum()), "both_wrong": int((~pc & ~qc).sum()),
                    "prediction_disagreements": int((p != q).sum())})
        buffer = io.BytesIO()
        np.savez(buffer, **arrays)
        pin = write_new(target / (row["key"].replace("/", "__") + ".npz"), buffer.getvalue())
        results.append({**{k: row[k] for k in ("key", "seed", "arm", "dimension", "penalty")},
                        "evaluated": evaluated, "score_arrays": pin})
        print(json.dumps({"phase": "test", "complete": index + 1, "of": 36}), flush=True)
    assert sum(len(row["evaluated"]) for row in results) == 828 and len(pairs) == 360
    grouped = collections.defaultdict(list)
    for row in results:
        for item in row["evaluated"]:
            grouped[row["arm"], item["id"]].append(item)
    summary = []
    for (arm, name), items in sorted(grouped.items()):
        assert len(items) == 3
        summary.append({"arm": arm, "id": name,
            "test_accuracy_mean": sum(item["test"]["accuracy"] for item in items) / 3,
            "test_macro_f1_mean": sum(item["test"]["macro_f1"] for item in items) / 3,
            "test_nll_mean": sum(item["test"]["nll"] for item in items) / 3,
            "test_brier_mean": sum(item["test"]["brier"] for item in items) / 3})
    report = {"schema": "data_metric_rank_compiler_test_v1", "passed": True,
        "plan_sha256": plan_sha, "candidate_seal_sha256": seal_sha, "test_opened": marker,
        "rows": results, "summary": summary, "classification_pairs": pairs,
        "candidate_count": 720, "reference_count": 108, "affine_applications": 828,
        "encoder_calls": 0, "fit_calls": 0, "gradient_calls": 0,
        "fresh_blind_claimed": False, "selection": "none",
        "array_reads": common.ARRAY_READS, "wall_seconds": time.perf_counter() - START,
        "cpu_seconds": time.process_time() - CPU_START}
    pin = write_json(root / "TEST_RESULT.json", report)
    receipt = {"passed": True, "test_result": pin, "candidate_seal_sha256": seal_sha,
               "wall_seconds": time.perf_counter() - START,
               "cpu_seconds": time.process_time() - CPU_START}
    write_json(root / "TEST_EXECUTION.json", receipt)
    print(json.dumps(receipt), flush=True)


if __name__ == "__main__":
    root, digest, seal = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
    try:
        run(root, digest, seal)
    except BaseException as error:
        write_json(root / "TEST_FAILURE.json", {"error": repr(error), "plan_sha256": digest,
                                                "seal_sha256": seal, "no_automatic_retry": True})
        raise
