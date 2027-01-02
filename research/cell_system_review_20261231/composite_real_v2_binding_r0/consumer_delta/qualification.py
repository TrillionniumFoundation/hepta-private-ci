"""Admit recovered final execution evidence, never a raw score alone.

This verifies local provenance bindings and recorded qualification. It is not
authentication of a remote provider or an independent repeat of the task data.
"""
import math
import time
from pathlib import Path

from bundle_io import FROZEN, canonical, digest, document, regular_bytes
from artifact_binding_v2 import FINAL_SCHEMA, read_bound_run

EXECUTION_KEYS = {"three_fixed_stages_returned_zero", "final_sources_match",
                  "complete_results_verified", "no_stage_or_finalization_error"}
COMPLETION_KEYS = {"all_receipts_bind_protocol", "input_bytes_match", "label_bytes_match",
                   "prediction_bytes_match", "complete_episode_count", "unchanged_F32_artifacts",
                   "scientific_decision_schema", "scientific_decision_status",
                   "fixed_primary_method", "production_unchanged"}


def all_true(values, expected_keys):
    return type(values) is dict and set(values) == expected_keys and all(value is True for value in values.values())


def qualify_fixture(path, expected_sha, protocol):
    """Different schema, permitted only in an immutable test-only store mode."""
    raw = regular_bytes(path, 8192)
    if digest(raw) != expected_sha:
        raise ValueError("test fixture bytes differ")
    value = document(raw)
    if (value.get("schema") != "hepta.composite-store.test-only-fixture.v1"
            or value.get("test_only") is not True or value.get("scientific_adoption") is not False
            or value.get("eligible") is not True
            or value.get("target_bundle_id") != protocol["bundles"]["safe_composite"]
            or value.get("quality_protocol_sha256") != protocol["quality_protocol_sha256"]):
        raise ValueError("unqualified or unbound test-only fixture")
    return dict(kind="test_only", evidence_sha256=expected_sha, scientific_adoption=False,
                quality_protocol_sha256=protocol["quality_protocol_sha256"],
                warning="FABRICATED TRANSACTION FIXTURE, NOT SCIENTIFIC ADOPTION")


def qualify_scientific(run_path, expected_sha, protocol):
    run = Path(run_path)
    # This cap bounds local file processing; it does not renew execution authority.
    final_raw, final, raws = read_bound_run(run, expected_sha, deadline=time.perf_counter() + 10)
    if (final.get("schema") != FINAL_SCHEMA
            or final.get("status") != "OfflineCompositeAccepted"
            or final.get("scientific_status") != "OfflineCompositeAccepted"
            or final.get("execution_succeeded") is not True
            or final.get("eligibility_authority") != "FINAL_EXECUTION_DECISION.json only"
            or final.get("error") is not None
            or final.get("production_model_modified") is not False
            or final.get("old_single_context_decision") != "NoUpdate"
            or not all_true(final.get("execution_checks"), EXECUTION_KEYS)
            or not all_true(final.get("completion_checks"), COMPLETION_KEYS)):
        raise ValueError("final execution did not qualify")
    stages = final.get("stages")
    if (type(stages) is not list or [entry.get("stage") for entry in stages] != ["generate", "predict", "score"]
            or any(type(entry.get("returncode")) is not int or entry["returncode"] != 0 for entry in stages)):
        raise ValueError("three successful fixed scientific stages required")
    names = ("PROTOCOL.json", "DATA_RECEIPT.json", "PREDICTION_RECEIPT.json", "SCORES.json",
             "ADOPTION_RESULT.json", "inputs.jsonl.gz", "labels.jsonl.gz", "predictions.jsonl.gz")
    hashes = {name: digest(raw) for name, raw in raws.items()}
    quality = document(raws["PROTOCOL.json"])
    if (hashes["PROTOCOL.json"] != protocol["quality_protocol_sha256"]
            or raws["PROTOCOL.json"] != regular_bytes(FROZEN / "QUALITY_PROTOCOL.json")
            or final["protocol_sha256"] != hashes["PROTOCOL.json"]
            or final["scientific_decision_sha256"] != hashes["ADOPTION_RESULT.json"]):
        raise ValueError("scientific protocol or decision was substituted")
    data, prediction, scores, decision = [document(raws[name]) for name in names[1:5]]
    if any(value["protocol_sha256"] != hashes["PROTOCOL.json"] for value in (data, prediction, scores, decision)):
        raise ValueError("receipt protocol mismatch")
    if (data["inputs_sha256"] != hashes["inputs.jsonl.gz"]
            or prediction["inputs_sha256"] != hashes["inputs.jsonl.gz"]
            or data["labels_sha256"] != hashes["labels.jsonl.gz"]
            or prediction["predictions_sha256"] != hashes["predictions.jsonl.gz"]
            or data["independent_episodes"] != quality["task"]["independent_episodes"]
            or prediction["counts"]["episodes"] != quality["task"]["independent_episodes"]):
        raise ValueError("complete scientific files/counts mismatch")
    if (decision.get("schema") != "hepta.phase4.safe-gate-offline-decision.v1"
            or decision.get("status") != "OfflineCompositeAccepted" or decision.get("mode") != "fresh_quality"
            or decision.get("primary_method_fixed_before_labels") != "safe_gate"
            or decision.get("failed_gates") != [] or decision.get("production_model_modified") is not False
            or decision.get("old_single_context_decision") != "NoUpdate"
            or decision.get("prior_or_rule_tuned_on_labels") is not False
            or decision.get("source_or_law_labels_used_for_routing") is not False
            or decision.get("stored_f32_count") != 50 or decision.get("actual_cell_count") != 2):
        raise ValueError("scientific decision or fixed method mismatch")
    episodes, events = data["independent_episodes"], data["observation_events"]
    if type(events) is not int or not 0 < events <= quality["task"]["maximum_observation_events"]:
        raise ValueError("bounded actual observation count required")
    expected_counts = dict(episodes=episodes, gate_initial=episodes, gate_observe=events,
        gate_forecast=episodes, actual_model_initial=2 * episodes, actual_model_observe=2 * events,
        actual_model_forecast=2 * episodes, oracle_initial=2 * episodes, oracle_observe=2 * events,
        oracle_forecast=2 * episodes, safety_calls=episodes)
    if (prediction["counts"] != expected_counts
            or prediction.get("task_labels_read") is not False
            or prediction.get("source_or_law_used_for_routing") is not False
            or decision.get("all_four_method_outputs_retained") is not True):
        raise ValueError("actual computation or data-separation receipt mismatch")
    checks = {}
    groups, policy = quality["task"]["group_order"], quality["task_quality_policy"]
    if set(scores["groups"]) != {law + "/" + group for law in ("retention", "target") for group in groups}:
        raise ValueError("incomplete scientific groups")
    for law in ("retention", "target"):
        for group in groups:
            label = law + "/" + group
            item = scores["groups"][label]
            if item["episodes"] != quality["task"]["episodes_per_law_per_group"]:
                raise ValueError("group population mismatch")
            parent, safe = (item["metrics"][method] for method in ("parent", "safe_gate"))
            if not all(type(value[key]) in (int, float) and math.isfinite(value[key])
                       for value in (parent, safe) for key in ("log_loss", "tail_nll_mean")):
                raise ValueError("nonfinite quality metric")
            if law == "target":
                checks[label + "/mean_nll"] = safe["log_loss"] - parent["log_loss"] <= policy["target_each_group_mean_nll_regression_max"]
            else:
                for key, limit in (("log_loss", "retention_each_group_mean_nll_regression_max"),
                                   ("tail_nll_mean", "retention_each_group_tail_nll_regression_max")):
                    checks[label + "/" + key] = safe[key] - parent[key] <= policy[limit]
    pooled = scores["pooled"]["target"]["metrics"]
    checks["target_pooled_mean_nll_gain"] = pooled["parent"]["log_loss"] - pooled["safe_gate"]["log_loss"] > policy["target_pooled_mean_nll_gain_must_exceed"]
    checks.update(numerical_gate=prediction.get("numerical_gate") is True,
                  both_actual_label_ratio_checks=scores.get("both_actual_label_ratio_checks") is True,
                  old_single_context_NoUpdate_unchanged=digest(regular_bytes(FROZEN / "BASELINE_NOUPDATE.json")) == quality["old_NoUpdate_sha256"],
                  original_model_bytes_unchanged=prediction.get("original_model_bytes_unchanged") is True)
    if not all(checks.values()) or decision.get("checks") != checks:
        raise ValueError("scientific gates disagree with recomputed recorded metrics")
    return dict(kind="qualified_scientific_research", evidence_sha256=expected_sha,
                scientific_adoption=True, production_adoption=False,
                quality_protocol_sha256=hashes["PROTOCOL.json"], files_sha256=hashes,
                complete_artifact_set_sha256=final["artifact_set_sha256"],
                recomputed_gate_checks=checks, labels_parsed=False,
                evidence_limit="verified recovered local bytes and recorded metrics; no provider authentication")
