"""Read-only evidence for retiring a stale compute reservation."""
from datetime import datetime, timezone
import re

from hepta_compute_base import (
    COLAB_TERMINAL, RouterError, account_identity, task_owned_colab_allocation,
)


def age_seconds(timestamp):
    try:
        return (datetime.now(timezone.utc) - datetime.fromisoformat(timestamp)).total_seconds()
    except (TypeError, ValueError):
        return -1


def eligible(record):
    if record.get("adoption") or record["state"] not in {
        "EFFECT_PENDING", "RECONCILIATION_REQUIRED", "REMOTE_TERMINAL", "CLEANUP_PENDING", "RELEASE_PENDING",
    }:
        return False
    effects = record.get("effects", {})
    timeout = record.get("intent", {}).get("timeout")
    if type(timeout) is not int or not 1 <= timeout <= 43200:
        return False
    if not effects or min(age_seconds(effect.get("at")) for effect in effects.values()) < 3600:
        return False
    dispatch = effects.get("run" if record["provider"] == "colab" else "submit")
    return dispatch is None or age_seconds(dispatch.get("at")) >= timeout + 3600


def verify_account_and_time(record, account, observed_at):
    if (account_identity(record["provider"], account) != record.get("account_identity_sha256")
            or not 0 <= age_seconds(observed_at) <= 60):
        raise RouterError("RETIREMENT_IDENTITY_OR_FRESHNESS_UNVERIFIED")


def colab_evidence(router, record, max_bytes):
    receipts = record.get("receipts", {})
    endpoints = {receipt["endpoint"] for receipt in receipts.values()
                 if task_owned_colab_allocation(record, receipt)}
    if len(endpoints) != 1:
        return None
    endpoint, = endpoints
    effects = record["effects"]
    observation = receipts.get("observation", {})
    if "run" in effects:
        if (not record.get("adapter_job_id") or observation.get("job_id") != record["adapter_job_id"]
                or observation.get("state") not in COLAB_TERMINAL or observation.get("endpoint") != endpoint
                or observation.get("cloud_execution_stopped") is not True or not record.get("outputs")):
            return None
        # Keep the normal collection route available for jobs that still have
        # local outputs to retrieve. An absence proves nothing about those bytes.
        disposition = "previously_terminal_outputs_retained"
    elif "submit_local" not in effects and not record.get("adapter_job_id"):
        disposition = "not_dispatched_by_router"
    else:
        return None

    inventory = router.call(record, ["manage", "inventory"])
    verify_account_and_time(record, inventory["account"], inventory.get("observed_at"))
    assignments = inventory.get("assignments", {})
    consumption = inventory.get("consumption", {})
    runtimes = assignments.get("runtimes")
    count = consumption.get("assignments_count")
    if (assignments.get("status") != "available" or consumption.get("status") != "available"
            or not isinstance(runtimes, list) or type(count) is not int or count != len(runtimes)):
        raise RouterError("RETIREMENT_ASSIGNMENT_INVENTORY_UNVERIFIED")
    seen = {item.get("endpoint") for item in runtimes}
    if len(seen) != count or not all(isinstance(value, str) and value for value in seen):
        raise RouterError("RETIREMENT_ASSIGNMENT_INVENTORY_UNVERIFIED")
    if endpoint in seen:
        raise RouterError("RETIREMENT_RUNTIME_PRESENT")
    if "run" in effects:
        router.verify_retained_outputs(record, max_bytes)
    return {"method": "colab_account_assignments_and_consumption", "endpoint": endpoint,
            "assignment_count": count, "observed_at": inventory["observed_at"],
            "execution_history": disposition}


def kaggle_evidence(router, record):
    if set(record["effects"]) != {"submit"} or record["effects"]["submit"].get("status") not in {"unknown", "started"}:
        return None
    key = record["provider_request_id"]
    receipt = router.call(record, ["batch", "reservation-absence", "--request-id", key])
    verify_account_and_time(record, receipt["account"], receipt.get("observed_at"))
    source_hash = record.get("execution_source", {}).get("sha256", record["intent"].get("source_sha256"))
    inventory = receipt.get("inventory", {})
    target = receipt.get("notebook_ref", "")
    if (receipt.get("schema") != "hepta-kaggle-reservation-absence-v1" or receipt.get("request_id") != key
            or not isinstance(source_hash, str) or not re.fullmatch(r"[a-f0-9]{64}", source_hash)
            or receipt.get("source_sha256") != source_hash or receipt.get("timeout_seconds") != record["intent"]["timeout"]
            or receipt.get("session_lookup") != "typed_not_found"
            or receipt.get("notebook_lookup") not in {"typed_not_found", "masked_with_original_validation_rejection"}
            or not re.fullmatch(re.escape(receipt["account"]["username"]) + r"/[a-z0-9-]+", target)
            or inventory.get("all_pages_completed") is not True or inventory.get("target_checked") is not True
            or inventory.get("collision_found") is not False):
        raise RouterError("RETIREMENT_NOTEBOOK_EVIDENCE_UNVERIFIED")
    return {"method": "kaggle_exact_session_not_found", "notebook_ref": target,
            "notebook_lookup": receipt["notebook_lookup"], "inventory": inventory,
            "observed_at": receipt["observed_at"], "execution_history": "historical_effect_unchanged"}


def evidence_for(router, record, max_bytes):
    if not eligible(record):
        return None
    if record["provider"] == "colab":
        return colab_evidence(router, record, max_bytes)
    if record["provider"] == "kaggle":
        return kaggle_evidence(router, record)
    return None
