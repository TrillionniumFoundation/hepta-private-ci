"""Arithmetic/provenance audit of actual eight-run CV training JSON; no autograd."""

from collections import Counter
import hashlib
import json
import math
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "runtime/media_cv_training_v1/formal_metadata"
SOURCE = "d78d883473beba7f40c20aaf62cef3aadf545094df0f68c4d4344a3a9cac4f09"
PROTOCOL = "5aa0b2973f22db715c646c8c86bd1017fa6c8ff6f9d8fc4e34a12d32bb8914e4"
QUALIFICATION = "32ddcbfdeb6d391d27eb2c7d383b86740eb08dbc3d254e02dce61bb9f089543f"
ANCESTORS = ("hepta-17-32", "ordinary-17-32", "hepta-29-32", "ordinary-29-32")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def identity(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def close(a, b):
    return math.isclose(a, b, rel_tol=2e-12, abs_tol=2e-12)


def history(updates, total):
    return {"schema": "hepta.v3.completed-residual-history", "completed_episodes": updates * 5,
            "completed_updates": updates, "residual_sum": total,
            "mean": total / (updates * 5) if updates else 0.0, "strength": 1.0}


def quantiles(values):
    ordered = sorted(values)
    result = {}
    for label, p in (("minimum", 0.0), ("p25", 0.25), ("median", 0.5), ("p75", 0.75), ("maximum", 1.0)):
        x = (len(ordered) - 1) * p
        lo, hi = math.floor(x), math.ceil(x)
        result[label] = ordered[lo] + (x - lo) * (ordered[hi] - ordered[lo])
    return result


def review():
    verified = json.loads((BASE / "VERIFIED.json").read_bytes())
    assignment = json.loads((BASE / "FORMAL_ASSIGNMENT.json").read_bytes())
    collection = json.loads((BASE / "TRAINING_COLLECTION.json").read_bytes())
    assert sha(BASE / "FORMAL_ASSIGNMENT.json") == verified["assignment_sha256"]
    assert sha(BASE / "TRAINING_COLLECTION.json") == verified["training_collection_sha256"]
    assert len(assignment["runs"]) == len(collection["shards"]) == len(verified["runs"]) == 8
    expected = {(a, seed) for a in ANCESTORS for seed in (2026120701, 2026120702)}
    assert {(r["ancestor"], r["replicate"]) for r in assignment["runs"]} == expected
    runtime = assignment["runtime"]
    summaries, initial, all_norms, differences = [], {}, {k: [] for k in ("actor", "generator")}, []
    all_unused, raw_counts = {k: Counter() for k in all_norms}, Counter()
    counters = {key: 0 for key in ("planned_requests", "attempted_requests", "returned_requests", "committed_update_requests")}
    for position, (assigned, shard, retained) in enumerate(zip(assignment["runs"], collection["shards"], verified["runs"], strict=True)):
        assert assigned["index"] == retained["index"] == position
        directory = BASE / f"run-{position:02d}/scientific_result"
        top, plan = (json.loads((directory / name).read_bytes()) for name in ("RESULTS.json", "PLAN.json"))
        assert sha(directory / "RESULTS.json") == shard["results_sha256"] == retained["scientific_result_sha256"]
        assert sha(directory / "PLAN.json") == shard["plan_sha256"]
        assert top["status"] == "complete_assigned_shard" and top["role"] == "TRAIN"
        assert top["assigned_run_ids"] == plan["assigned_run_ids"] == [assigned["run_id"]]
        assert plan["source"] == {"manifest_sha256": SOURCE, "files": 110, "root": plan["source"]["root"]}
        assert identity(plan["protocol"]) == plan["protocol_sha256"] == top["protocol_sha256"] == PROTOCOL
        assert plan["qualification_sha256"] == QUALIFICATION
        assert top["source_sha256"] == SOURCE and top["runtime"] == plan["runtime"] == runtime
        assert top["completed_runs"] == len(top["runs"]) == 1
        assert top["qualification_checks"] is None and top["new_selection_TEST_completed"] is False
        path = directory / assigned["run_id"] / "RESULTS.json"
        run = json.loads(path.read_bytes())
        assert all(run[key] == value for key, value in top["runs"][0].items())
        assert run["status"] == "complete" and run["complete_formal_endpoint"] is True
        assert run["failure_count"] == 0 and run["planned_updates"] == run["completed_updates"] == len(run["updates"]) == 32
        assert run["frozen_critics_unchanged"] is True and run["checkpoint_roundtrip"] is None
        assert run["full_physical_gradient_claimed"] is False and run["semantic_qualification"] is False
        assert run["ancestor"] == assigned["ancestor"] and run["replicate"] == assigned["replicate"]
        assert run["arm"] == "joint_media_cv_anchor"
        binding = run["binding"]
        assert binding["source_sha256"] == SOURCE and binding["protocol_sha256"] == PROTOCOL
        assert binding["runtime"] == runtime and binding["run_id"] == assigned["run_id"] and binding["qualification"] is False
        for key in counters:
            assert run[key] == 160
            counters[key] += run[key]
        ancestor = run["ancestor"]
        assert ancestor not in initial or initial[ancestor] == run["initial_model_sha256"]
        initial[ancestor] = run["initial_model_sha256"]
        previous, total, changed = run["initial_model_sha256"], 0.0, 0
        norms = {key: [] for key in all_norms}
        max_primal_difference = 0.0
        for index, update in enumerate(run["updates"]):
            stats = update["statistics"]
            prior = history(index, total)
            prior_pin = hashlib.sha256(json.dumps(prior, sort_keys=True, allow_nan=False).encode()).hexdigest()
            assert update["update"] == index and update["completed_updates"] == index + 1
            assert update["model_before_sha256"] == previous
            assert update["population"] == {"expected": 5, "observed": 5, "failures": 0, "success_filter_used": False}
            baseline = stats["historical_baseline"]
            assert baseline["history_sha256"] == prior_pin and baseline["mean"] == prior["mean"]
            assert baseline["prior_updates"] == baseline["update"] == index and baseline["prior_episodes"] == 5 * index
            assert baseline["expected_episodes"] == stats["episodes"] == 5
            assert stats["gamma"] == 2.0 and stats["coefficient"] == 1.0
            assert stats["anchor_weight"] == stats["anchor_weight_both_groups"] == 0.05
            assert stats["rules"] == {"estimator": "text_rb_raw_media_cv", "actor_risk_weight": 1.0,
                                      "generator_risk_weight": 1.0, "coefficient": 1.0}
            assert stats["critic_frozen_unchanged"] is True and stats["single_scalar_objective_gradient"] is True
            assert stats["combined_global_clip"] is False and stats["optimizer_steps"] == 1
            assert stats["generator_from_action_log_probability_l2"] is None
            assert stats["joint_block_gradients_match_shared_scalar"] is None
            assert stats["actual_full_net_replaced"] is False and stats["proxy_is_not_substituted_for_actual_objective"] is True
            assert stats["old_study_endpoint_or_history_updated"] is False
            assert stats["new_scientific_episodes"] == stats["counterfactual_files_written"] == 0
            assert stats["unused_gradient_rule"] == "preserve autograd None; Adam skips absent gradients"
            assert stats["group_surrogate_values"]["actor"] == stats["group_surrogate_values"]["generator"]
            values = update["committed_history_values"]
            actual = stats["actual_service_returns"]
            canonical, proxy, residual = (stats[key] for key in ("canonical_text_rb_risks", "smooth_proxy_values", "canonical_minus_proxy_values"))
            assert values == canonical and all(len(row) == 5 for row in (values, actual, canonical, proxy, residual))
            assert all(math.isfinite(x) for row in (values, actual, canonical, proxy, residual) for x in row)
            assert all(-1.019 <= x <= 1 for x in actual)
            assert close(-math.log(math.fsum(math.exp(-2 * x) for x in actual) / 5) / 2, stats["actual_service_ce"])
            assert close(math.fsum(values) / 5, stats["current_risk_population_mean_for_next_update_only"])
            assert all(close(c - p, d) for c, p, d in zip(canonical, proxy, residual, strict=True))
            differences.extend(residual)
            assert len(stats["emission_identity_checks"]) == 5
            for check in stats["emission_identity_checks"]:
                assert check["fixed_and_pathwise_values_equal"] is True
                assert check["linked_derivative_preserved_with_fixed_forward_value"] is True
                assert check["predeclared_scalar_proxy_discrepancy_bound"] == 1e-12
                delta = check["original_linked_minus_fixed_proxy"]
                assert math.isfinite(delta) and abs(delta) <= 1e-12
                max_primal_difference = max(max_primal_difference, abs(delta))
            raw_counts[stats["raw_core_gradient_tensors"]] += 1
            for group in norms:
                record = stats["gradient_norms"][group]
                raw, clipped, unused = (record[key] for key in ("raw_l2", "clipped_l2", "unused_parameters"))
                assert math.isfinite(raw) and raw >= 0 and math.isfinite(clipped) and 0 <= clipped <= min(raw, 5.0) + 1e-8
                assert type(unused) is int and unused >= 0
                assert close(clipped, raw * min(1.0, 5.0 / (raw + 1e-6)))
                norms[group].append(raw); all_norms[group].append(raw); all_unused[group][unused] += 1
            total = math.fsum((total, *values))
            assert update["history"] == history(index + 1, total)
            changed += update["model_after_sha256"] != previous
            previous = update["model_after_sha256"]
        assert run["history"] == history(32, total) and run["final_model_sha256"] == previous
        checkpoint = run["final_checkpoint"]
        assert checkpoint["binding"] == binding and checkpoint["history"] == run["history"]
        assert checkpoint["model_sha256"] == previous and checkpoint["completed_updates"] == 32 and checkpoint["exported"] is True
        summaries.append({"run_id": assigned["run_id"], "result_sha256": sha(path), "model_changed_updates": changed,
                          "final_checkpoint_sha256": checkpoint["sha256"], "final_optimizer_sha256": checkpoint["optimizer_sha256"],
                          "maximum_linked_minus_fixed_proxy": max_primal_difference,
                          "norms": {group: {**quantiles(rows), "clipped_updates": sum(v > 5 for v in rows),
                                             "first_8_median": quantiles(rows[:8])["median"],
                                             "last_8_median": quantiles(rows[-8:])["median"]} for group, rows in norms.items()}})
    assert all(count == 1280 for count in counters.values()) and all(len(rows) == 256 for rows in all_norms.values())
    return {"schema": "hepta.independent-media-cv-formal-training-review.v1", "status": "passed_metadata_arithmetic",
            "source_sha256": SOURCE, "protocol_sha256": PROTOCOL, "qualification_sha256": QUALIFICATION,
            "runtime": runtime, "complete_runs": 8, "completed_updates": 256, "request_counts_recomputed": counters,
            "input_pins": {name: sha(BASE / name) for name in ("VERIFIED.json", "FORMAL_ASSIGNMENT.json", "TRAINING_COLLECTION.json")},
            "all_baseline_history_hashes_and_commits_valid": True, "all_256_actual_service_CEs_recomputed": True,
            "all_1280_canonical_minus_proxy_values_recomputed": True, "all_8_model_checkpoint_hash_chains_valid": True,
            "all_256_clipping_formulas_recomputed_per_group": True,
            "norms": {group: {**quantiles(rows), "clipped_updates": sum(v > 5 for v in rows),
                              "unused_tensor_count_distribution": dict(all_unused[group])} for group, rows in all_norms.items()},
            "canonical_minus_proxy": {**quantiles(differences), "maximum_absolute": max(map(abs, differences))},
            "raw_core_tensor_count_distribution": dict(raw_counts), "run_summaries": summaries,
            "formal_live_generator_action_path_diagnostic": "not rerun: all 256 fields are None; separate same-source qualification owns it",
            "formal_shared_scalar_autograd_diagnostic": "not rerun: all 256 fields are None; separate same-source qualification owns it",
            "frozen_critic_fields_and_immutable_source_checks_consistent": True,
            "checkpoint_tensor_restore_or_media_bytes_reverified_by_this_script": False,
            "new_autograd_calls": 0, "new_optimizer_updates": 0, "new_scientific_requests": 0,
            "training_scores_are_independent_TEST": False, "variance_dominance_or_TEST_gain_claimed": False,
            "Adam_update_scale_inferred_as_5_over_rawnorm": False}


if __name__ == "__main__":
    result = review()
    path = ROOT / "portfolio_math/MEDIA_CV_FORMAL_TRAINING_REVIEW_V1.json"
    path.write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    print(json.dumps({"path": str(path), "sha256": sha(path), "status": result["status"],
                      "norms": result["norms"], "canonical_minus_proxy": result["canonical_minus_proxy"]}))
