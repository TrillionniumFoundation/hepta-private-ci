"""Source-only contract for retiring a source-proven pre-science lost runtime.

This contract never manufactures a scientific terminal receipt. The original
scientific ledger and failed transport records remain unchanged. It authorizes
only a new local control-retirement observation bound to the original request.
"""
from datetime import datetime, timezone
import copy
import re
import uuid
from stage_failure_evidence import need, canonical, digest, validate_absence_failure
from stage_cpu600_failure_v2 import FAILURE_SCHEMA, RETIREMENT_SCHEMA

SCHEMA = "hepta-colab-pre-science-runtime-absence-v1"
OBS_SCHEMA = "hepta-colab-original-private-endpoint-absence-v1"
PHASE = "pre_science_runtime_absent"
HEX = re.compile(r"[0-9a-f]{64}\Z")
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,255}\Z")


def instant(value):
    need(isinstance(value, str), "STAGE_ABSENCE_TIMESTAMP_INVALID")
    try:
        answer = datetime.fromisoformat(value)
    except ValueError:
        need(False, "STAGE_ABSENCE_TIMESTAMP_INVALID")
    need(answer.tzinfo is not None, "STAGE_ABSENCE_TIMESTAMP_INVALID")
    return answer.astimezone(timezone.utc)


def original_scope(record, job, raw_phase):
    failure = validate_absence_failure(job, raw_phase)
    need(record.get("phase") == "bound" and record.get("owned_runtime") is True
         and record.get("owned_kernel") is True
         and all(type(record.get(k)) is int and record[k] == 1 for k in (
             "runtime_submit_attempts", "kernel_submit_attempts"))
         and type(record.get("release_submit_attempts", 0)) is int
         and record.get("release_submit_attempts", 0) == 0,
         "STAGE_ABSENCE_ORIGINAL_MANAGER_STATE")
    need(job["idempotency_key"] == record["key"]
         and job["profile_hash"] == record["profile_hash"]
         and job["endpoint"] == record["endpoint"] and job["kernel_id"] == record["kernel_id"]
         and job["session_id"] == record["client_session_id"], "STAGE_ABSENCE_ORIGINAL_JOB_BINDING")
    spec = record.get("requested_spec")
    need(type(spec) is dict and set(spec) == {"variant", "accelerator", "shape"}
         and all(isinstance(v, str) and ID.fullmatch(v) for v in spec.values()),
         "STAGE_ABSENCE_ORIGINAL_RESOURCE_SPEC")
    need(isinstance(record.get("account_email"), str) and record["account_email"].strip(),
         "STAGE_ABSENCE_ORIGINAL_ACCOUNT_REQUIRED")
    notebook = record.get("notebook_hash")
    try:
        need(str(uuid.UUID(notebook)) == notebook, "STAGE_ABSENCE_ORIGINAL_NOTEBOOK_IDENTITY")
    except (ValueError, TypeError, AttributeError):
        need(False, "STAGE_ABSENCE_ORIGINAL_NOTEBOOK_IDENTITY")
    account_sha = digest(("colab:" + record["account_email"].strip().casefold()).encode())
    contract = job["private_input"]["contract"]
    need(contract["router_binding"]["account_identity_sha256"] == account_sha,
         "STAGE_ABSENCE_ORIGINAL_PRIVATE_ACCOUNT")
    scope = {"provision_key": record["key"], "job_id": job["job_id"],
             "account_identity_sha256": account_sha, "notebook_hash": notebook,
             "endpoint": job["endpoint"], "kernel_id": job["kernel_id"],
             "session_id": job["session_id"], "profile_sha256": job["profile_hash"],
             "payload_sha256": job["payload_sha256"], "code_sha256": job["code_sha256"],
             "runner_sha256": job["runner_sha256"], "requested_spec": dict(spec),
             "private_contract_sha256": digest(canonical(contract)),
             "router_binding": copy.deepcopy(contract["router_binding"]),
             "original_phase_sha256": digest(raw_phase)}
    return scope, failure


def verify_observation(value, scope, checked_at, maximum_age=60):
    required = {"schema", "scope", "scope_sha256", "read_started_at", "observed_at",
                "response_type", "notebook_identity_verified", "variant_accelerator_identity_verified",
                "request_spec_bound", "shape_echo_available", "account_identity_verified",
                "provider_read_count", "assignment_endpoint_ids_unique", "assignment_list_count",
                "consumption_assignment_count", "original_endpoint_count", "global_account_idle_claimed",
                "remote_mutation_performed"}
    need(type(value) is dict and set(value) == required and value["schema"] == OBS_SCHEMA
         and value["scope"] == scope and value["scope_sha256"] == digest(canonical(scope))
         and value["response_type"] == "GetAssignmentResponse", "STAGE_ABSENCE_OBSERVATION_IDENTITY")
    need(all(value[k] is True for k in ("notebook_identity_verified", "variant_accelerator_identity_verified",
              "request_spec_bound", "account_identity_verified", "assignment_endpoint_ids_unique"))
         and all(value[k] is False for k in ("shape_echo_available", "global_account_idle_claimed", "remote_mutation_performed")),
         "STAGE_ABSENCE_OBSERVATION_FLAGS")
    need(type(value["provider_read_count"]) is int and value["provider_read_count"] == 3
         and type(value["original_endpoint_count"]) is int and value["original_endpoint_count"] == 0
         and type(value["assignment_list_count"]) is int and 0 <= value["assignment_list_count"] <= 64
         and type(value["consumption_assignment_count"]) is int
         and value["consumption_assignment_count"] == value["assignment_list_count"],
         "STAGE_ABSENCE_INVENTORY_NOT_CONFIRMED")
    start, finish, checked = instant(value["read_started_at"]), instant(value["observed_at"]), instant(checked_at)
    need(0 <= (finish-start).total_seconds() <= 120 and 0 <= (checked-finish).total_seconds() <= maximum_age,
         "STAGE_ABSENCE_OBSERVATION_STALE")
    return start, finish


def retirement(record, job, raw_phase, observations, at, *, worker, release_binding):
    scope, failure = original_scope(record, job, raw_phase)
    need(release_binding.get("job_id") == job["job_id"]
         and release_binding.get("original_runner_sha256") == job["runner_sha256"]
         and release_binding.get("account_auth_protocol_sdk_identity_preserved") is True
         and release_binding.get("registry_or_job_state_written") is False
         and release_binding.get("original_runner_only_read_never_imported_or_executed") is True,
         "STAGE_ABSENCE_ORIGINAL_RELEASE_BINDING")
    need(type(observations) is list and len(observations) == 2, "STAGE_ABSENCE_TWO_OBSERVATIONS_REQUIRED")
    _, first = verify_observation(observations[0], scope, at, maximum_age=300)
    start, second = verify_observation(observations[1], scope, at, maximum_age=60)
    need(start >= first and 2 <= (second-first).total_seconds() <= 300,
         "STAGE_ABSENCE_OBSERVATIONS_NOT_ORDERED")
    need(worker.get("observation") in {"PID_ABSENT_THIS_READ", "PID_REUSED_DIFFERENT_START_TICKS"}
         and worker.get("original_pid") == job["worker_pid"]
         and worker.get("original_start_ticks") == job["worker_start_ticks"],
         "STAGE_ABSENCE_ORIGINAL_WORKER_UNCONFIRMED")
    schema = RETIREMENT_SCHEMA if failure["schema"] == FAILURE_SCHEMA else SCHEMA
    proof = {"schema": schema, "scope": scope, "scope_sha256": digest(canonical(scope)),
             "at": at, "original_manager_record_sha256": digest(canonical(record)),
             "original_manager_phase": record["phase"], "original_scientific_state": job["state"],
             "source_bound_failure": failure, "original_worker": copy.deepcopy(worker),
             "original_registered_release_resolution": copy.deepcopy(release_binding),
             "observations": copy.deepcopy(observations), "current_original_endpoint_absent": True,
             "atomic_provider_snapshot": False, "future_absence_proven": False,
             "historical_upload_partial_effects": "unchanged_unknown",
             "scientific_terminal_receipt_created": False, "scientific_success_claimed": False,
             "scientific_ledger_row_changed": False, "remote_mutation_performed": False,
             "original_request_must_not_be_replayed": True, "new_allocation_authority": False}
    return proof


def validate_retained(record):
    """Recheck the exact historical snapshot, without claiming fresh absence."""
    need(type(record) is dict and record.get("phase") == PHASE, "STAGE_ABSENCE_RETAINED_PHASE")
    saved = record.get("pre_science_absence_retirement")
    need(type(saved) is dict and set(saved) == {
        "original_manager_record", "original_job_snapshot", "original_phase_log", "proof"},
        "STAGE_ABSENCE_RETAINED_ENVELOPE")
    previous, job, raw, proof = (saved[k] for k in (
        "original_manager_record", "original_job_snapshot", "original_phase_log", "proof"))
    need(type(previous) is dict and type(job) is dict and isinstance(raw, str) and type(proof) is dict,
         "STAGE_ABSENCE_RETAINED_SNAPSHOT")
    need(set(record) == set(previous) | {"pre_science_absence_retirement"}
         and all(record[k] == previous[k] for k in previous if k not in ("phase", "updated_at")),
         "STAGE_ABSENCE_ORIGINAL_MANAGER_FIELDS_CHANGED")
    expected = retirement(previous, job, raw.encode("utf-8"), proof["observations"], proof["at"],
                          worker=proof["original_worker"],
                          release_binding=proof["original_registered_release_resolution"])
    need(proof == expected, "STAGE_ABSENCE_RETAINED_PROOF_CHANGED")
    return proof


def public_retirement(record):
    proof = validate_retained(record)
    return {"schema": proof["schema"], "status": "RETIRED_PRE_SCIENCE_REMOTE_ABSENT",
            "key": record["key"], "job_id": proof["scope"]["job_id"], "retirement": proof,
            "scientific_ledger_row_changed": False, "scientific_terminal_receipt_created": False,
            "remote_mutation_performed": False, "original_request_must_not_be_replayed": True}
