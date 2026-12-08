"""Validate returned native originals; this module performs no execution."""
import hashlib
import json
import math
from pathlib import Path
import struct


def require(condition, message):
    if not condition:
        raise ValueError(message)


def nulls(value, fields):
    for field in fields:
        require(field in value and value[field] is None, "original error: " + field)


def training(trained, task):
    require(trained["fit"]["completion"] == {"Ok": None}, "original fit completion")
    fit = trained["fit"]["fit"]
    returned = fit["original_return"]
    require(fit["actual_training_rows"] == 1, "original training rows")
    nulls(returned, ["numerical_error", "model_postcheck_error", "dataset_postcheck_error", "source_postcheck_error"])
    require(returned["numerical_progress"]["completed_parameter_steps"] == task["steps"], "complete actual parameter steps")
    publication = fit["publication"]
    require(publication["complete"] is True and fit["publication_error"] is None, "complete actual publication")
    for original in [publication["root"], publication["descendant"]["original_publication"]]:
        require(original["dispatched"] is True and isinstance(original["original_receipt"]["registry_head_digest"], str), "actual publication ACK")
        nulls(original, ["publication_error", "floor_error", "archive_error", "artifact_postcheck_error", "source_postcheck_error"])
    nulls(publication["descendant"], ["pre_dispatch_error", "dataset_postcheck_error", "memory_postcheck_error"])
    return fit


def cold_return(cold, fit):
    original = cold["original"]
    require(original["readout_sha256"] == fit["returned_readout_sha256"], "whole cold readout identity")
    require(original["original_numerical_progress"] == fit["original_return"]["numerical_progress"], "cold retains actual partial counters")
    require(original["training_steps_executed_by_recovery"] == 0, "cold must not retrain")
    measurements = original["exact_metadata"]["measurements"]
    require(measurements["final_bce"] < measurements["initial_bce"], "actual training BCE decrease")
    require(measurements["maximum_training_probability_change"] > 0.0, "actual numerical change")
    return measurements


def relation(path, expected_sha):
    raw = Path(path).read_bytes()
    prefix = b"hepta.agentd.native-program-feedback-reception.v1\0"
    require(len(raw) <= 4 * 1024 * 1024 and hashlib.sha256(raw).hexdigest() == expected_sha, "complete next reception identity")
    require(raw.startswith(prefix), "actual reception domain")
    tail = memoryview(raw)[len(prefix):]
    parts = []
    for _ in range(9):
        require(len(tail) >= 8, "reception length absent")
        size = struct.unpack("<Q", tail[:8])[0]
        tail = tail[8:]
        require(size <= len(tail), "incomplete original reception")
        parts.append(bytes(tail[:size]))
        tail = tail[size:]
    require(not tail, "unexpected original reception bytes")
    envelope = json.loads(parts[8])
    require(envelope["schema"] == "hepta.registered-program.original-signed-outcome.v1", "actual Observer envelope")
    return envelope["relation"]


def next_task(next_return, config, fit, original_uses_bytes):
    require(next_return["program"]["completion"] == {"Ok": None}, "actual next program completion")
    program = next_return["program"]["complete_result"]
    require(isinstance(program["actual_actor_goal_error"], bool), "actual next Outcome label")
    require(program["research"]["status"] == "original_received" and program["learned_selector_used"] is False, "research reception and fixed selector")
    shadow = program["pre_outcome_readout_shadow"]
    publication = fit["publication"]
    require(shadow["status"] == "CURRENT_SHADOW_RETURN", "actual current shadow")
    pairs = [(shadow["readout_sha256"], fit["returned_readout_sha256"]),
        (shadow["artifact_payload_sha256"], publication["payload_sha256"]),
        (shadow["full_manifest_sha256"], publication["descendant"]["original_publication"]["manifest_sha256"]),
        (shadow["native_dataset_sha256"], fit["native_dataset_sha256"]),
        (shadow["next_task_run_id"], config["next_program"]["run_id"])]
    require(all(left == right for left, right in pairs), "next task full model/Dataset/manifest binding")
    root = Path(config["output"])
    require((root / "gradient/REPLAY-USES.json").read_bytes() == original_uses_bytes, "old original Replay bytes unchanged")
    old = json.loads(original_uses_bytes)["sources"]
    session = shadow["new_source_session"]
    nulls(session, ["signature_archive_error", "signature_admission_error", "grant_archive_error", "grant_admission_error"])
    require(session["historical_signatures_or_policies_renewed"] is False and session["numerical_consumer_submitted"] is True, "new session never renews historical originals")
    batch = session["grant_batch"]
    require(batch["batch_error"] is None and batch["completed_grants"] == len(old), "complete actual successor grants")
    require(batch["signed_intent_sha256"] == shadow["source_use"]["fresh_signed_payload_sha256"], "new signed intent join")
    require(len(batch["grant_returns"]) == len(old), "full successor original roster")
    for captured, prior in zip(batch["grant_returns"], old):
        require(captured["archive_error"] is None, "original grant archive")
        returned = captured["returned"]
        nulls(returned, ["return_error", "cut_completion_error", "authority_postcheck_error"])
        require(returned["dispatch"] == "SUBMITTED", "actual grant dispatch")
        current = returned["original_return"]
        require(all(current[field] == prior[field] for field in ["policy_id", "owner", "consumer", "workspace", "memory"]), "same original policy identity")
        require(current["policy_revision"] == prior["policy_revision"] + 1, "strict actual successor revision")
        expires = current["expires_at_unix_seconds"]
        require(expires > prior["expires_at_unix_seconds"] and expires * 1000 <= shadow["source_use"]["fresh_expires_at_original_ms"], "new policy bounded by its new signature")
    require(shadow["actual_before_decision_ledger_head"] == shadow["actual_after_shadow_ledger_head"] and isinstance(shadow["actual_before_decision_ledger_head"], str), "prediction before Decision and Outcome")
    require(shadow["completed_dot_products"] == 2, "exactly two original next-task dots")
    nulls(shadow, ["numerical_error", "numerical_postcheck_error", "dataset_postcheck_error", "memory_postcheck_error", "artifact_postcheck_error", "after_shadow_ledger_error", "completed_clock_error"])
    values = shadow["returned_values"]
    require(len(values) == 2, "full original next-task score roster")
    for value in values:
        probability = value["new_uncalibrated_goal_error"]
        require(isinstance(probability, (int, float)) and math.isfinite(probability) and 0 <= probability <= 1, "finite actual probability")
        require(value["authored_baseline"] == 0.5 and value["qualified_upper_risk"] is None, "no unearned calibration qualification")
    require(any(abs(value["new_uncalibrated_goal_error"] - 0.5) > 1e-12 for value in values), "at least one next-task number actually changed")
    require(json.loads((root / "software-next-task/PRE-OUTCOME-READOUT-SHADOW.json").read_bytes()) == shadow, "complete original shadow archived")
    observed = relation(root / "software-next-task/native-reception/ORIGINAL.bundle", program["research"]["bundle_sha256"])
    require(shadow["protected_completed_unix_ms"] <= observed["observed_at_ms"], "actual prediction completed before observed Outcome")
    require(observed["semantic_source_sha256"] == shadow["feature_source_sha256"], "same complete feature source")
    return program, shadow
