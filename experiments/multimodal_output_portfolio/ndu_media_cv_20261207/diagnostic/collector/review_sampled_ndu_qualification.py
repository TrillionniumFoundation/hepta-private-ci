"""Independently audit retained qualification JSON; no new model execution.

Recomputes populations, committed baseline arithmetic, service CE/moments,
update/checkpoint chains, and per-update qualification counters. Autograd
comparison flags are audited as actual execution receipts, not rerun here.
"""

import hashlib
import json
import math
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE = "c1f5efcc2d10876a9280472e9c6d32833d32d76be9e015889f8828a6399fbf55"
PROTOCOL = "511b5c1976fa0bd0eb1a992d970176028b39db74a79b9f3ef11d740c28eceefd"
TOP_PIN = "2c53e5e96e56905406ffa3a57b8fa2423e1f869672f1a88021ebc4dcba125ddd"
ANCESTORS = ("hepta-17-32", "ordinary-17-32", "hepta-29-32", "ordinary-29-32")
RULES = {
    "joint_score_anchor": ("score", 1.0, 1.0),
    "joint_text_rb_anchor": ("text_rb", 1.0, 1.0),
    "anchor_only": ("score", 0.0, 0.0),
    "actor_risk_text_rb_anchor": ("text_rb", 1.0, 0.0),
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def close(left, right):
    return math.isclose(left, right, rel_tol=1e-12, abs_tol=1e-12)


def ce(values):
    low = min(values)
    return low - math.log(math.fsum(math.exp(-2 * (value - low)) for value in values) / len(values)) / 2


def history(updates, total):
    return {"schema": "hepta.v3.completed-residual-history", "completed_updates": updates,
            "completed_episodes": updates * 5, "residual_sum": total,
            "mean": total / (updates * 5) if updates else 0.0, "strength": 1.0}


def review():
    directory = ROOT / "runtime/sampled_ndu_qualification_raw_runs"
    manifest = json.loads((directory / "MANIFEST.json").read_text())
    top_path = ROOT / "runtime/SAMPLED_NDU_CPU_QUALIFICATION_V2_R2_SCIENTIFIC_RESULTS.json"
    require(sha(top_path) == TOP_PIN, "Top-level original result bytes differ")
    top = json.loads(top_path.read_text())
    require(top["source_sha256"] == SOURCE and top["protocol_sha256"] == PROTOCOL
            and top["role"] == "QUALIFICATION" and top["status"] == "qualified", "Wrong executed profile")
    expected = {f"{ancestor}--r2026120701--{arm}" for ancestor in ANCESTORS for arm in RULES}
    require(set(top["assigned_run_ids"]) == expected and len(top["assigned_run_ids"]) == 16, "Qualification run family differs")
    summaries = {f"{row['ancestor']}--r{row['replicate']}--{row['arm']}": row for row in top["runs"]}
    require(set(summaries) == expected and len(top["runs"]) == 16, "Missing/duplicated run summaries")
    declared = {row["path"]: row for row in manifest["files"]}
    require(set(declared) == {name + "/RESULTS.json" for name in expected}, "Raw result population differs")
    roundtrips, comparisons, live_paths, counts = 0, 0, 0, {key: 0 for key in ("planned_requests", "attempted_requests", "returned_requests", "committed_update_requests")}
    rows, initial, clip_counts = [], {}, {arm: {"actor": 0, "generator": 0} for arm in RULES}
    for name in sorted(expected):
        relative = name + "/RESULTS.json"
        path = directory / relative
        pin = declared[relative]
        require(path.stat().st_size == pin["bytes"] and sha(path) == pin["sha256"], "A raw per-run result changed")
        run = json.loads(path.read_text())
        summary = summaries[name]
        require(all(run[key] == value for key, value in summary.items()), "Per-run result differs from the original summary")
        require(run["status"] == "complete" and run["failure_count"] == 0 and run["planned_updates"] == 2
                and run["completed_updates"] == 2 and len(run["updates"]) == 2
                and run["complete_formal_endpoint"] is False and run["frozen_critics_unchanged"] is True,
                "Qualification completion/role differs")
        binding = run["binding"]
        require(binding["source_sha256"] == SOURCE and binding["protocol_sha256"] == PROTOCOL
                and binding["qualification"] is True and binding["run_id"] == name
                and binding["runtime"] == top["runtime"], "A run is bound to another code/profile/runtime")
        for key in counts:
            require(run[key] == 10, "Qualification request denominator differs")
            counts[key] += run[key]
        ancestor, arm = run["ancestor"], run["arm"]
        estimator, w_actor, w_generator = RULES[arm]
        if ancestor in initial:
            require(initial[ancestor] == run["initial_model_sha256"], "Matched arms did not start from the same model")
        initial[ancestor] = run["initial_model_sha256"]
        previous, total = run["initial_model_sha256"], 0.0
        for index, update in enumerate(run["updates"]):
            stats = update["statistics"]
            prior = history(index, total)
            baseline = stats["historical_baseline"]
            prior_pin = hashlib.sha256(json.dumps(prior, sort_keys=True, allow_nan=False).encode()).hexdigest()
            require(update["update"] == index and update["completed_updates"] == index + 1
                    and update["model_before_sha256"] == previous
                    and update["population"] == {"expected": 5, "observed": 5, "failures": 0, "success_filter_used": False},
                    "A complete actual update or model chain is missing")
            require(baseline["history_sha256"] == prior_pin and baseline["prior_updates"] == index
                    and baseline["prior_episodes"] == index * 5 and baseline["update"] == index
                    and baseline["expected_episodes"] == 5 and baseline["mean"] == prior["mean"]
                    and baseline["strength"] == 1.0 and stats["same_batch_or_future_baseline_used"] is False,
                    "Baseline does not equal the complete prior history frozen before this batch")
            require(stats["rules"] == {"estimator": estimator, "actor_risk_weight": w_actor, "generator_risk_weight": w_generator}
                    and stats["arm"] == arm and stats["estimator"] == estimator and stats["gamma"] == 2.0
                    and stats["episodes"] == stats["current_risk_population_count"] == 5
                    and stats["anchor_weight_both_groups"] == 0.05 and stats["critic_frozen_unchanged"] is True
                    and stats["unsupported_failure_rows_filtered"] == 0,
                    "An actual update changed the registered objective/group rules/population")
            values = update["committed_history_values"]
            service = stats["actual_service_returns"]
            physical = stats["actual_full_net_returns_unchanged"]
            closed = stats["audit_close_full_net_if_present"]
            require(all(len(v) == 5 for v in (values, service, physical, closed))
                    and all(math.isfinite(x) for v in (values, service, physical, closed) for x in v)
                    and all(-1.019 <= value <= 1 for value in service)
                    and all(full <= net <= srv for full, net, srv in zip(closed, physical, service, strict=True)),
                    "An actual five-request return population or cost ordering differs")
            actual_moments = [math.expm1(-2 * value) / 2 for value in service]
            require(close(stats["actual_service_ce"], ce(service))
                    and close(stats["actual_full_net_ce_without_separate_audit_close"], ce(physical))
                    and close(stats["mean_actual_sampled_service_risk"], math.fsum(actual_moments) / 5)
                    and close(stats["current_risk_population_mean_for_next_update_only"], math.fsum(values) / 5),
                    "A reported CE/moment/committed mean does not recompute from actual returns")
            if estimator == "score":
                require(all(close(a, b) for a, b in zip(values, actual_moments, strict=True)), "Score history does not contain the full actual sample moment")
            comparison = stats["joint_block_gradients_match_shared_scalar"]
            require(comparison is (True if w_actor == w_generator else None), "Common-scalar comparison was omitted or claimed for the asymmetric arm")
            comparisons += comparison is True
            path_l2 = stats["generator_from_action_log_probability_l2"]
            require(math.isfinite(path_l2) and path_l2 > 0, "The registered actual generator-action path lacks a finite nonzero witness")
            live_paths += 1
            for group in ("actor", "generator"):
                norm = stats["gradient_norms"][group]
                require(math.isfinite(norm["raw_l2"]) and norm["raw_l2"] >= 0
                        and math.isfinite(norm["clipped_l2"]) and 0 <= norm["clipped_l2"] <= 5 + 1e-8
                        and norm["clipped_l2"] <= norm["raw_l2"] + 1e-8,
                        "A retained gradient norm violates the fixed group clipping contract")
                clip_counts[arm][group] += norm["raw_l2"] > 5
            rows.append({"run_id": name, "update": index, "shared_scalar_comparison": comparison,
                         "generator_from_action_log_probability_l2": path_l2,
                         "gradient_norms": stats["gradient_norms"], "score_population": stats["score_population"],
                         "raw_core_gradient_sha256": update["raw_core_gradient_sha256"]})
            total = math.fsum((total, *values))
            require(update["history"] == history(index + 1, total), "History commit arithmetic differs")
            previous = update["model_after_sha256"]
        require(run["history"] == history(2, total) and run["final_model_sha256"] == previous, "Final model/history differs from the complete chain")
        checkpoint = run["final_checkpoint"]
        require(checkpoint["binding"] == binding and checkpoint["history"] == run["history"]
                and checkpoint["model_sha256"] == previous and checkpoint["completed_updates"] == 2
                and checkpoint["path"] == "CHECKPOINT-0002.pt" and checkpoint["exported"] is True,
                "Final checkpoint receipt is not the completed qualified endpoint")
        require(run["checkpoint_roundtrip"] == {"completed_updates": 2, "history_equal": True, "model_equal": True, "optimizer_equal": True},
                "A real checkpoint roundtrip receipt failed")
        roundtrips += 1
    recomputed = {"all_frozen_critics_unchanged": True, "checkpoint_roundtrips": roundtrips,
                  "generator_action_path_nonzero_batches": live_paths, "joint_gradient_comparisons": comparisons, "passed": True}
    require(recomputed == top["qualification_checks"], "Top-line qualification counters differ from original per-update receipts")
    result = {"schema": "hepta.independent-sampled-ndu-qualification-receipt-review.v1",
              "original_results_sha256": TOP_PIN, "raw_transfer_manifest_sha256": sha(directory / "MANIFEST.json"),
              "source_sha256": SOURCE, "protocol_sha256": PROTOCOL, "runtime": top["runtime"],
              "raw_run_results_verified": len(expected), "request_counts_recomputed": counts,
              "qualification_checks_recomputed": recomputed, "all_baseline_history_and_model_chains_valid": True,
              "all_service_CEs_and_actual_sample_moments_recomputed": True,
              "gradient_clip_activated_batches_by_arm": clip_counts, "update_receipts": rows,
              "actual_autograd_rerun_by_this_review": False, "actual_media_sha_rechecked_by_this_review": False,
              "raw_core_tensors_rechecked_by_this_review": False,
              "real_execution_receipts_not_synthetic_fixtures": True,
              "qualification_proves_training_efficacy_or_global_optimality": False,
              "unbiased_clipped_Adam_update_claimed": False,
              "scope": "independent JSON/hash/arithmetic audit of original actual CPU qualification; media and raw tensors have separate archive verification"}
    return result


if __name__ == "__main__":
    report = review()
    destination = ROOT / "portfolio_math/SAMPLED_NDU_QUALIFICATION_V2_REVIEW.json"
    destination.write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    print(json.dumps({key: value for key, value in report.items() if key != "update_receipts"}, sort_keys=True, indent=2))
