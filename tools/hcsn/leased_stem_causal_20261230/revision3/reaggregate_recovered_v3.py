#!/usr/bin/env python3
"""Audit immutable V3 records without fitting or running a model.

This is a new recovery audit, not a reconstruction of the lost audit receipt.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import math
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

EXPECTED_RESULT = "d75ead25abd508471ccf77c4f3f1b515ba7a1fc39d53dadf828f822e75159525"
EXPECTED_SOURCE = "f35405ec268edcbb78bf9baf87276644dadb7dfea6937fa81141ffeb64da3892"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def audit(result_path: Path, source_path: Path) -> dict:
    start = time.perf_counter()
    result_bytes, source_bytes = result_path.read_bytes(), source_path.read_bytes()
    assert sha(result_bytes) == EXPECTED_RESULT
    assert sha(source_bytes) == EXPECTED_SOURCE
    with zipfile.ZipFile(io.BytesIO(result_bytes)) as rz:
        assert rz.testzip() is None
        blobs = {name: rz.read(name) for name in rz.namelist()}
    with zipfile.ZipFile(io.BytesIO(source_bytes)) as sz:
        assert sz.testzip() is None
        source_hashes = {name: sha(sz.read(name)) for name in sz.namelist()}
    records = {k: json.loads(v) for k, v in blobs.items() if k.endswith(".json")}
    result = records["RESULT.json"]
    source_freeze = records["SOURCE_FREEZE.json"]
    selection = records["FROZEN_SELECTION.json"]
    holdout_start = records["HOLDOUT_START.json"]
    assert len(source_hashes) == 21
    assert source_hashes == result["sources"] == source_freeze["sources"] == selection["sources"]
    assert source_freeze["task_seed_runs"] == 0 and selection["test_generated"] is False
    assert result["execution_complete"] is True
    assert datetime.fromisoformat(source_freeze["at_utc"]) <= datetime.fromisoformat(selection["frozen_at_utc"]) <= datetime.fromisoformat(holdout_start["at_utc"])
    assert sha(blobs["FROZEN_HEADS.npz"]) == result["frozen_heads_sha256"] == selection["heads_sha256"]
    assert sha(blobs["FROZEN_SELECTION.json"]) == result["frozen_selection_sha256"] == holdout_start["frozen_selection_sha256"]
    assert sha(blobs["EPISODES.jsonl.gz"]) == result["episodes_sha256"]
    assert holdout_start["completed_training_replicas"] == 8
    assert [r["replica"] for r in selection["records"]] == list(range(8))
    for key in ("core_id", "runtime_id"):
        assert selection[key] == result["identity"][key]
    heads = np.load(io.BytesIO(blobs["FROZEN_HEADS.npz"]), allow_pickle=False)
    sensitivity = []
    expected_head_names = set()
    for record in selection["records"]:
        replica = record["replica"]
        assert record == records[f"TRAIN_VALIDATION_r{replica}.json"]
        assert record["test_generated"] is False and len(record["arms"]) == 13
        assert len(record["selected_hidden"]) == len(set(record["selected_hidden"])) == 8
        for arm, detail in record["arms"].items():
            name = f"r{replica}__{arm}"
            expected_head_names.add(name)
            head = heads[name]
            assert head.shape == (71,) and head.dtype == np.dtype("float32") and np.isfinite(head).all()
            assert sha(head.astype("<f4").tobytes()) == detail["selected"]["head_sha256"]
            candidates = detail["all_candidates"]
            assert len(candidates) == 8
            best = min(range(8), key=lambda j: candidates[j]["metrics"]["mse"])
            assert best == detail["selected_index"] and candidates[best] == detail["selected"]
            sensitivity.append({"replica": replica, "arm": arm,
                "nonbias_raw_l2": float(np.linalg.norm(head[:-1].astype(np.float64))),
                "bias": float(head[-1]), "ridge": detail["selected"]["ridge"],
                "regularized_condition": detail["selected"]["diagnostic"]["regularized_condition"],
                "minimum_train_scale": min(detail["fit"]["train_scale"])})
    assert len(expected_head_names) == 104 and set(heads.files) == expected_head_names
    heads.close()
    rows = [json.loads(line) for line in gzip.decompress(blobs["EPISODES.jsonl.gz"]).splitlines()]
    assert len(rows) == 2048
    assert len({(r["replica"], r["split"], r["episode"]) for r in rows}) == 2048
    assert len({r["input_sha256"] for r in rows}) == 2048
    methods = sorted(rows[0]["methods"])
    assert len(methods) == 29 and all(sorted(r["methods"]) == methods for r in rows)
    max_difference = {"per_episode": 0.0, "panel_means": 0.0, "summary": 0.0, "contrasts": 0.0}

    def close(actual, expected, scope):
        a, b = np.asarray(actual, dtype=np.float64), np.asarray(expected, dtype=np.float64)
        assert a.shape == b.shape and np.isfinite(a).all() and np.isfinite(b).all()
        max_difference[scope] = max(max_difference[scope], float(np.max(np.abs(a - b), initial=0)))
        np.testing.assert_allclose(a, b, rtol=1e-10, atol=1e-10)

    panels = {}
    choices = np.array([-1.0, 0.0, 1.0])
    action_mismatches = {"raw_vs_bounded": 0, "bounded_vs_q24": 0}
    for replica in range(8):
        for split in ("test_id", "test_shift"):
            group = [r for r in rows if r["replica"] == replica and r["split"] == split]
            assert len(group) == 128 and {r["episode"] for r in group} == set(range(128))
            target = np.array([r["target"] for r in group])
            reference = records[f"HOLDOUT_r{replica}_{split}.json"]
            assert reference["count"] == 128 and reference["frozen_selection_sha256"] == result["frozen_selection_sha256"]
            by_method = {}
            best_possible_cost = np.min((target[:, None] + choices) ** 2 + .2 * choices ** 2, axis=1)
            for method in methods:
                data = [r["methods"][method] for r in group]
                pred = np.array([d["prediction"] for d in data])
                assert np.isfinite(pred).all()
                raw_scores = -2 * pred[:, None] * choices - 1.2 * choices ** 2
                scores = raw_scores / np.maximum(1.0, np.abs(raw_scores).max(axis=1))[:, None]
                action = choices[np.argmax(scores, axis=1)]
                raw_action = choices[np.argmax(raw_scores, axis=1)]
                q24_action = choices[np.argmax(np.rint(scores * (1 << 24)).astype(np.int64), axis=1)]
                for field, value in (("action", action), ("raw_action", raw_action), ("q24_action", q24_action)):
                    assert np.array_equal(value, [d[field] for d in data])
                action_mismatches["raw_vs_bounded"] += int(np.count_nonzero(raw_action != action))
                action_mismatches["bounded_vs_q24"] += int(np.count_nonzero(q24_action != action))
                loss = {"mse": (pred - target) ** 2,
                        "action_cost": (target + action) ** 2 + .2 * action ** 2}
                loss["hindsight_regret"] = loss["action_cost"] - best_possible_cost
                for field, value in loss.items():
                    close(value, [d[field] for d in data], "per_episode")
                close(np.abs(scores).max(axis=1), [d["score_max_abs"] for d in data], "per_episode")
                metrics = {k: float(np.mean(v)) for k, v in loss.items()}
                metrics["nonzero_action_fraction"] = float(np.mean(action != 0))
                for field, value in metrics.items():
                    close(value, reference["methods"][method][field], "panel_means")
                by_method[method] = metrics
            panels[(replica, split)] = by_method
    assert action_mismatches == {"raw_vs_bounded": 0, "bounded_vs_q24": 0}
    for split in ("test_id", "test_shift"):
        for method in methods:
            for field in ("mse", "action_cost", "hindsight_regret", "nonzero_action_fraction"):
                value = float(np.mean([panels[(i, split)][method][field] for i in range(8)]))
                close(value, result["summary"]["methods"][split][method][field], "summary")
    gates = {}
    for name, expected in result["summary"]["primary_contrasts"].items():
        split, comparator, field = name.split(":")
        differences = [panels[(i, split)][comparator][field] - panels[(i, split)]["mode_diff"][field] for i in range(8)]
        margin = .01 if field == "mse" else .005
        count = sum(x > margin for x in differences)
        probability = sum(math.comb(8, k) for k in range(count, 9)) / 256
        value = {"values": differences, "mean": float(np.mean(differences)),
                 "above_margin_replicas": count, "one_sided_sign_p": probability,
                 "practical_margin": margin, "bonferroni_alpha": .05 / 8,
                 "passes": probability <= .05 / 8}
        for field, item in value.items():
            close(item, expected[field], "contrasts")
        gates[name] = value
    assert len(gates) == 8
    passed = sum(g["passes"] for g in gates.values())
    assert passed == result["summary"]["gates_passed"] == 1
    assert result["summary"]["all_eight_gates_pass"] is False
    return {"schema": "hepta.causal-v3.recovered-arithmetic-audit.v1", "pass": True,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "script_sha256": sha(Path(__file__).read_bytes()), "results_zip_sha256": EXPECTED_RESULT,
        "source_zip_sha256": EXPECTED_SOURCE, "sources_verified": 21, "heads_verified": 104,
        "episodes_verified": 2048, "methods_per_episode": 29, "panels_verified": 16,
        "new_model_forwards": 0, "new_fits": 0, "new_task_seed_runs": 0,
        "wall_seconds": time.perf_counter() - start, "maximum_absolute_differences": max_difference,
        "action_mismatches": action_mismatches, "primary_gates_passed": passed,
        "gates": gates, "head_sensitivity": sensitivity,
        "scope": ["New receipt after local container loss; the lost earlier audit is not reconstructed.",
                  "Checks saved predictions, arithmetic, selection records and immutable identities; does not rerun feature/model prediction.",
                  "Original V3 cold-reloaded NPZ heads; selection JSON and indices remained in memory. This audit reads stored JSON, not a claim about original cold reload.",
                  "No evidence of production deployment, IEEE-wide bounds, RSI or superiority follows from these checks."]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--result", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    receipt = audit(args.result, args.source)
    args.output.write_text(json.dumps(receipt, indent=2, ensure_ascii=False, allow_nan=False) + "\n")
    print(json.dumps({k: v for k, v in receipt.items() if k not in ("gates", "head_sensitivity")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
