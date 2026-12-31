"""Current-resource absence retirement; historical scientific effects stay unknown.

This is separate from the retained pre-science closure. No TAIL relaxation,
provider mutation, scientific replay, or inference from an exception class.
"""
import hashlib
import json
import re
from datetime import datetime, timezone

PHASE = "current_resource_absence_v1"
FIELD = "current_resource_absence_v1"
TERMINAL = "RETIRED_ABSENT_HISTORY_UNKNOWN"
SCHEMA = "hepta-colab-current-resource-absence-retirement-v1"
HEX = re.compile(r"[a-f0-9]{64}\Z")
UUID = re.compile(r"[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}\Z")
SAFE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,255}\Z")
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,119}\Z")
PINS = {
    "hepta_colab.py": "491247ea4b3c57d1df63227badc12176eb8567ad290e10d3a829e2b06fe44756",
    "remote_runner.py": "2943b41378097ca035410fd9d60b1f8e9b565ab390236b19e0af86ce4fa766b3",
    "colab_private_cpu600.py": "1c300b275fdf0d75d5e25fb012caa829a3979dddd90ba6cee50cc8f4fc5f94c9",
    "stage_phase_receipts.py": "0d7a935f3ff89a6fdf796e14d2b2225ccca4a421115f283daf455528ed9504c4",
    "stage_upload_diagnostics.py": "16a44081f282c8ce38eb0a68d7c1c86cc850fea8aab1a668954b4eab5ac4edb5",
}
DISPATCHER_SHA = "17b14ce00e6ce19f11580467662c0ab884849273377e3c9ed84a94cd8e66b264"
PROCESS = {
    "name": "private-cpu-process-600-as16g-v1", "wall_seconds": 600,
    "address_space_bytes": 17179869184, "cpu_soft_seconds": 550,
    "cpu_hard_seconds": 560, "file_bytes": 4194304, "nofile": 64,
    "core_bytes": 0, "nice": 15, "affinity_count": 1,
    "scope": "scientific-child-process", "cgroup_enforced": False,
    "aggregate_memory_or_CPU_quota_claimed": False,
}
RESOURCE = {
    "schema": "hepta-colab-resource-private-v1",
    "name": "private-ml-cpu600-as16g-art96m-v1",
    "limits": {"max_artifact_bytes": 100663296, "max_output_bytes": 8388608,
               "max_wall_seconds": 600, "max_work_file_bytes": 4194304},
    "sha256": "5262a4deef15c0351b85daf87ff8afea07fc8582ce7f865f4adcae45cf7bf625",
}
EFFECTS = {"allocate": "confirmed", "bind": "confirmed",
           "submit_local": "confirmed", "run": "unknown"}
LIMITS = {"seconds": 600, "read_bytes": 33554432, "write_bytes": 8388608,
          "provider_calls": 24, "json_bytes": 1048576,
          "max_inspections": 16}
ALLOWED = {"unassign_max": 0, "execute": 0, "upload": 0, "allocation": 0,
           "kernel_delete": 0, "interrupt": 0, "scientific_ledger_writes": 0}


class CloseError(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def need(ok, code):
    if not ok:
        raise CloseError(code)


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def exact(a, b):
    return canonical(a) == canonical(b)


def clone(value):
    return json.loads(canonical(value))


def unique(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            need(key not in result, "DUPLICATE_JSON_KEY")
            result[key] = value
        return result
    def constant(_):
        raise CloseError("NONFINITE_JSON")
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=constant)


def error_type(exc):
    cls = type(exc)
    def label(name):
        value = type.__getattribute__(cls, name)
        return value if type(value) is str and re.fullmatch(
            r"[A-Za-z_][A-Za-z0-9_.]{0,127}", value) else "REDACTED"
    result = {"module": label("__module__"), "class": label("__name__")}
    if type(exc) is CloseError:
        result["code"] = object.__getattribute__(exc, "code")
    return result


def now():
    return datetime.now(timezone.utc).isoformat()


def seconds(value):
    need(type(value) is str, "TIME_TYPE")
    result = datetime.fromisoformat(value)
    need(result.tzinfo is not None, "TIME_ZONE")
    return result.timestamp()


def private_contract(value):
    need(type(value) is dict and set(value) == {
        "schema", "protocol_sha256", "process_profile", "archive", "files",
        "manifest_sha256", "total_bytes", "router_binding"}, "PRIVATE_FIELDS")
    need(value["schema"] == "hepta-colab-private-inputs-cpu600-v1"
         and value["protocol_sha256"] == PINS["colab_private_cpu600.py"]
         and exact(value["process_profile"], PROCESS), "CPU600_CONTRACT")
    files = value["files"]
    need(type(files) is list and 1 <= len(files) <= 16, "PRIVATE_FILE_COUNT")
    seen, total = set(), 0
    for row in files:
        need(type(row) is dict and set(row) == {"name", "bytes", "sha256"},
             "PRIVATE_FILE_FIELDS")
        name = row["name"]
        need(type(name) is str and NAME.fullmatch(name) and name not in seen
             and name not in {"manifest.json", "hepta-input-attestation.json",
                              "hepta-process-resources.json"}, "PRIVATE_NAME")
        seen.add(name)
        need(type(row["bytes"]) is int and 0 <= row["bytes"] <= 4194304
             and type(row["sha256"]) is str and HEX.fullmatch(row["sha256"]),
             "PRIVATE_FILE_PIN")
        total += row["bytes"]
    need(type(value["total_bytes"]) is int and value["total_bytes"] == total
         and total <= 8388608, "PRIVATE_TOTAL")
    archive = value["archive"]
    need(type(archive) is dict and set(archive) == {"bytes", "sha256"}
         and type(archive["bytes"]) is int and 0 < archive["bytes"] <= 9437184
         and type(archive["sha256"]) is str and HEX.fullmatch(archive["sha256"]),
         "ARCHIVE_PIN")
    need(type(value["manifest_sha256"]) is str and HEX.fullmatch(value["manifest_sha256"]),
         "MANIFEST_PIN")
    binding = value["router_binding"]
    need(type(binding) is dict and set(binding) == {
        "task_id", "intent_sha256", "account_identity_sha256"}, "ROUTER_BINDING_FIELDS")
    return value


def normal_original(record):
    need(type(record) is dict and not record.get("adoption")
         and not any(k in record for k in (FIELD, "cpu600_stage_close_v1",
                                          "cpu600_stage_close_current_v2"))
         and record.get("provider") == "colab"
         and record.get("state") == "RECONCILIATION_REQUIRED"
         and not record.get("outputs") and record.get("artifact_manifest") == {},
         "ORIGINAL_NORMAL_STATE")
    rid = record.get("request_id")
    need(type(rid) is str and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", rid),
         "REQUEST_ID")
    need(rid == "hcsn-r14-parameter-field-20261231-v1"
         and record.get("account") == "sunfo"
         and record.get("digest") == "fd2357e12d0251556060bd3f551e3b49f206ab27af576a272955652ce9bc8c68"
         and record.get("adapter_job_id") == "60f30406-ec4f-4070-8691-46d137aa3cba"
         and record.get("account_identity_sha256") ==
             "1fd6411625081413fdab90518e3636ba9e9a830c41208aa895d13a3167f42ca9",
         "FIXED_R14_ORIGINAL_REQUIRED")
    key = "hc-" + digest(rid.encode())[:40]
    need(record.get("provider_request_id") == key == record.get("provision_key"),
         "ORIGINAL_PROVIDER_KEY")
    intent = record["intent"]
    need(digest(canonical(intent)) == record["digest"], "INTENT_DIGEST")
    need(type(intent.get("timeout")) is int and intent["timeout"] == 600
         and intent.get("accelerator") == "cpu"
         and intent.get("colab_resource_profile") == RESOURCE["name"]
         and exact(intent.get("colab_resource_contract"), RESOURCE),
         "CPU600_NORMAL_PROFILE")
    execution = record["private_input_execution"]
    expected = clone(intent["colab_private_input_protocol"])
    expected.update(files=clone(intent["private_input_files"]),
                    total_bytes=intent["private_input_total_bytes"],
                    manifest_sha256=intent["private_input_manifest_sha256"],
                    router_binding={"task_id": rid, "intent_sha256": record["digest"],
                                    "account_identity_sha256": record["account_identity_sha256"]})
    private_contract(expected)
    need(exact(execution.get("private_inputs"), expected), "NORMAL_PRIVATE_JOIN")
    need(type(record.get("adapter_job_id")) is str and UUID.fullmatch(record["adapter_job_id"])
         and execution["job_id"] == record["adapter_job_id"], "NORMAL_JOB_JOIN")
    need(execution["code_sha256"] == intent["source_sha256"], "NORMAL_SOURCE_JOIN")
    need(set(record["effects"]) == set(EFFECTS)
         and all(record["effects"][k].get("status") == v for k, v in EFFECTS.items()),
         "ORIGINAL_EFFECTS")
    for name in ("allocate", "bind"):
        row = record["receipts"][name]
        need(row.get("key") == key and row.get("owned_runtime") is True
             and type(row.get("runtime_submit_attempts")) is int
             and row["runtime_submit_attempts"] == 1
             and row["endpoint"] == execution["endpoint"]
             and exact(row.get("resource_contract"), RESOURCE), "OWNED_ALLOCATION")
    bound = record["receipts"]["bind"]
    need(bound.get("phase") == "bound" and bound.get("owned_kernel") is True
         and type(bound.get("kernel_submit_attempts")) is int
         and bound["kernel_submit_attempts"] == 1
         and bound["kernel_id"] == execution["kernel_id"]
         and bound.get("bound_resource_contract_sha256") == RESOURCE["sha256"],
         "OWNED_KERNEL")
    for name in ("run", "observation"):
        row = record["receipts"][name]
        need(row.get("state") == "unknown" and row.get("cloud_execution_stopped") is False
             and type(row.get("submit_attempts")) is int and row["submit_attempts"] == 1
             and row.get("local_only_cancel") is False, "ORIGINAL_UNCERTAIN_RECEIPT")
        need(all(exact(row.get(k), v) for k, v in execution.items())
             and exact(row.get("resource_contract"), RESOURCE), "RECEIPT_EXECUTION_JOIN")
    return execution


def history(job, raw, diagnostics, phase_api):
    """Bind retained evidence without declaring pre-science or no remote effect."""
    private_contract(job["private_input"]["contract"])
    capture = {"schema": "hepta-colab-stage-receipts-v1",
               "adapter_source_sha256": PINS["hepta_colab.py"],
               "sink_source_sha256": PINS["stage_phase_receipts.py"]}
    need(exact(job["private_input"].get("phase_capture"), capture)
         and job.get("runner_sha256") == PINS["remote_runner.py"],
         "ORIGINAL_SOURCE_FAMILY")
    need(job.get("state") == "unknown" and type(job.get("submit_attempts")) is int
         and job["submit_attempts"] == 1 and job.get("cancel_requested_at") is None
         and job.get("receipt") is None and job.get("manifest") is None
         and type(job.get("wall_seconds")) is int and job["wall_seconds"] == 600,
         "ORIGINAL_JOB_STATE")
    need(type(job.get("code")) is str and len(job["code"].encode()) <= 262144,
         "ORIGINAL_CODE_CAP")
    need(digest(job["code"].encode()) == job.get("code_sha256"),
         "ORIGINAL_CODE_CONTENT_JOIN")
    request = {"profile_hash": job["profile_hash"], "code": job["code"],
               "artifacts": job["artifacts"], "wall_seconds": job["wall_seconds"],
               "runner_sha256": job["runner_sha256"], "adapter_schema": 2,
               "private_inputs": job["private_input"]["contract"],
               "phase_capture": capture}
    need(digest(canonical(request)) == job.get("payload_sha256"),
         "ORIGINAL_PAYLOAD_CONTENT_JOIN")
    binding = phase_api._binding(job, capture)
    rows = phase_api.decode_prefix(raw, binding)
    need(1 <= len(rows) <= 128 and all(exact(row["binding"], binding) for row in rows),
         "HISTORY_CHAIN_BINDING")
    need(all(rows[i]["observed_monotonic_ns"] >= rows[i-1]["observed_monotonic_ns"]
             for i in range(1, len(rows))), "HISTORY_TIME_ORDER")
    need(type(diagnostics) is dict
         and diagnostics.get("schema") == "hepta-colab-private-upload-error-v1"
         and exact(diagnostics.get("binding"), binding)
         and exact(diagnostics.get("archive"), job["private_input"]["contract"]["archive"])
         and diagnostics.get("diagnostic_source_sha256") == PINS["stage_upload_diagnostics.py"],
         "HISTORY_DIAGNOSTIC_IDENTITY")
    return {"binding": binding, "phase_bytes": len(raw),
            "phase_sha256": digest(raw), "phase_records": len(rows),
            "last_record_sha256": rows[-1]["record_sha256"],
            "diagnostic_sha256": digest(canonical(diagnostics)),
            "source_family_verified": True, "original_payload_verified": True,
            "historical_scientific_state": "unknown", "historical_remote_effect": "unknown",
            "pre_science_asserted": False, "absence_inferred_from_history": False}


def scope(record, job, normal):
    normal_original(normal)
    expected_account = digest(("colab:" + record["account_email"].strip().casefold()).encode())
    need(expected_account == normal["account_identity_sha256"], "ACCOUNT_IDENTITY")
    need(record.get("phase") == "bound" and record.get("owned_runtime") is True
         and record.get("owned_kernel") is True
         and type(record.get("runtime_submit_attempts")) is int
         and record["runtime_submit_attempts"] == 1
         and type(record.get("kernel_submit_attempts")) is int
         and record["kernel_submit_attempts"] == 1
         and type(record.get("release_submit_attempts", 0)) is int
         and record.get("release_submit_attempts", 0) == 0, "ORIGINAL_OWNED_MANAGER")
    need(exact(record.get("resource_contract"), RESOURCE)
         and record.get("bound_resource_contract_sha256") == RESOURCE["sha256"],
         "MANAGER_RESOURCE")
    execution = normal["private_input_execution"]
    need(record["key"] == normal["provision_key"]
         and record["profile_hash"] == job["profile_hash"]
         == normal["receipts"]["bind"]["profile_hash"], "MANAGER_PROFILE_JOIN")
    for name, manager_name in (("endpoint", "endpoint"), ("kernel_id", "kernel_id"),
                              ("session_id", "client_session_id")):
        need(job[name] == execution[name] == record[manager_name], "MANAGER_EXECUTION_JOIN")
    need(job["job_id"] == execution["job_id"]
         and job["idempotency_key"] == normal["provider_request_id"]
         and job["code_sha256"] == execution["code_sha256"]
         and job["payload_sha256"] == execution["payload_sha256"]
         and job["remote_dir"] == execution["remote_dir"]
         and exact(job["artifacts"], normal["intent"]["artifacts"])
         and exact(job["private_input"]["contract"], execution["private_inputs"]),
         "JOB_NORMAL_JOIN")
    spec = {"variant": "DEFAULT", "accelerator": "NONE", "shape": "STANDARD"}
    need(exact(record["requested_spec"], spec) and exact(record["actual_spec"], spec),
         "ORIGINAL_CPU_SPEC")
    need(UUID.fullmatch(record["notebook_hash"]) and UUID.fullmatch(job["job_id"])
         and UUID.fullmatch(job["kernel_id"]) and UUID.fullmatch(job["session_id"])
         and UUID.fullmatch(record["server_session_id"])
         and SAFE.fullmatch(job["endpoint"]), "ORIGINAL_IDENTIFIER")
    return {"request_id": normal["request_id"], "key": record["key"],
            "account_identity_sha256": expected_account, "job_id": job["job_id"],
            "notebook_hash": record["notebook_hash"], "endpoint": job["endpoint"],
            "kernel_id": job["kernel_id"], "session_id": job["session_id"],
            "server_session_id": record["server_session_id"], "session_name": record["session_name"],
            "profile_sha256": job["profile_hash"], "payload_sha256": job["payload_sha256"],
            "code_sha256": job["code_sha256"], "spec": spec, "resource": RESOURCE}


def validate_observation(row, expected_scope, checked_at):
    need(type(row) is dict and exact(row.get("scope"), expected_scope)
         and row.get("scope_sha256") == digest(canonical(expected_scope))
         and row.get("account_identity_verified") is True
         and row.get("request_spec_bound") is True and row.get("shape_echo_available") is False
         and row.get("assignment_endpoint_ids_unique") is True
         and row.get("provider_read_count") == 3
         and type(row.get("provider_read_count")) is int
         and row.get("atomic_provider_snapshot") is False, "ENDPOINT_OBSERVATION")
    start, end, now_at = seconds(row["started_at"]), seconds(row["observed_at"]), seconds(checked_at)
    need(start <= end <= now_at and now_at - start <= 300, "OBSERVATION_TIME")
    need(type(row.get("assignment_list_count")) is int and 0 <= row["assignment_list_count"] <= 64
         and type(row.get("consumption_assignment_count")) is int
         and 0 <= row["consumption_assignment_count"] <= 100000, "OBSERVATION_COUNT")
    if row.get("present") is False:
        need(row.get("response_type") == "GetAssignmentResponse"
             and row.get("notebook_identity_verified") is True
             and type(row.get("original_endpoint_count")) is int
             and row["original_endpoint_count"] == 0, "TYPED_ABSENCE_REQUIRED")
    else:
        need(row.get("present") is True and row.get("response_type") == "Assignment"
             and row.get("notebook_identity_verified") is False
             and type(row.get("original_endpoint_count")) is int
             and row["original_endpoint_count"] == 1, "TYPED_PRESENT_REQUIRED")
    return row


def validate_plan(plan):
    need(type(plan) is dict and set(plan) == {
        "schema", "scope", "original_normal_sha256", "snapshot_sha256",
        "history", "worker_identity", "source_files", "input_files", "limits", "allowed_effects"},
        "PLAN_FIELDS")
    history = plan["history"]
    need(plan["schema"] == SCHEMA and exact(plan["limits"], LIMITS)
         and exact(plan["allowed_effects"], ALLOWED)
         and type(history) is dict
         and history.get("historical_scientific_state") == "unknown"
         and history.get("historical_remote_effect") == "unknown"
         and history.get("pre_science_asserted") is False
         and history.get("absence_inferred_from_history") is False
         and history.get("source_family_verified") is True
         and history.get("original_payload_verified") is True, "PLAN_BOUNDARIES")
    worker = plan["worker_identity"]
    need(type(worker) is dict and set(worker) == {"pid", "start_ticks"}
         and type(worker["pid"]) is int and worker["pid"] > 0
         and type(worker["start_ticks"]) is str and worker["start_ticks"].isdigit(),
         "PLAN_WORKER_IDENTITY")
    return digest(canonical(plan))


def make_fence(plan):
    result = {"schema": "hepta-colab-future-original-request-fence-v1",
              "plan_sha256": validate_plan(plan),
              "scope_sha256": digest(canonical(plan["scope"])),
              "request_id": plan["scope"]["request_id"],
              "original_normal_sha256": plan["original_normal_sha256"],
              "created_at": now(), "original_request_must_not_be_replayed": True,
              "historical_scientific_state": "unknown"}
    validate_fence(result, plan)
    return result


def validate_fence(fence, plan):
    need(type(fence) is dict and set(fence) == {
        "schema", "plan_sha256", "scope_sha256", "request_id",
        "original_normal_sha256", "created_at",
        "original_request_must_not_be_replayed", "historical_scientific_state"},
        "FENCE_FIELDS")
    need(fence["schema"] == "hepta-colab-future-original-request-fence-v1"
         and fence["plan_sha256"] == validate_plan(plan)
         and fence["scope_sha256"] == digest(canonical(plan["scope"]))
         and fence["request_id"] == plan["scope"]["request_id"]
         and fence["original_normal_sha256"] == plan["original_normal_sha256"]
         and fence["original_request_must_not_be_replayed"] is True
         and fence["historical_scientific_state"] == "unknown", "FENCE_IDENTITY")
    seconds(fence["created_at"])
    return digest(canonical(fence))


def validate_worker(worker, plan):
    need(type(worker) is dict and set(worker) == {
        "original_pid", "original_start_ticks", "observation"}
         and worker["original_pid"] == plan["worker_identity"]["pid"]
         and worker["original_start_ticks"] == plan["worker_identity"]["start_ticks"]
         and worker["observation"] in {
             "PID_ABSENT_THIS_READ", "PID_REUSED_DIFFERENT_START_TICKS"},
         "ORIGINAL_WORKER_ENDED_REQUIRED")
    return worker


def validate_proof(proof, plan):
    ph = validate_plan(plan)
    need(type(proof) is dict and set(proof) == {
        "schema", "plan_sha256", "scope", "mode", "observations", "future_fence",
        "future_fence_sha256", "original_worker", "original_rechecked",
        "current_endpoint_absent", "provider_mutation_attempts",
        "scientific_state_unchanged", "historical_remote_effect",
        "pre_science_asserted", "original_request_must_not_be_replayed"},
        "PROOF_FIELDS")
    need(proof["schema"] == SCHEMA and proof["plan_sha256"] == ph
         and exact(proof["scope"], plan["scope"])
         and proof["mode"] == "CURRENT_ABSENCE_ONLY_HISTORY_UNKNOWN"
         and proof["original_rechecked"] is True
         and proof["current_endpoint_absent"] is True
         and type(proof["provider_mutation_attempts"]) is int
         and proof["provider_mutation_attempts"] == 0
         and proof["scientific_state_unchanged"] == "unknown"
         and proof["historical_remote_effect"] == "unknown"
         and proof["pre_science_asserted"] is False
         and proof["original_request_must_not_be_replayed"] is True,
         "PROOF_BOUNDARY")
    need(validate_fence(proof["future_fence"], plan) == proof["future_fence_sha256"],
         "PROOF_FUTURE_FENCE")
    validate_worker(proof["original_worker"], plan)
    rows = proof["observations"]
    need(type(rows) is list and len(rows) == 2, "ABSENCE_PAIR_REQUIRED")
    for row in rows:
        validate_observation(row, plan["scope"], rows[-1]["observed_at"])
        need(row["present"] is False, "ENDPOINT_NOT_ABSENT")
    need(seconds(rows[1]["started_at"]) - seconds(rows[0]["observed_at"]) >= 2,
         "ABSENCE_SEPARATION")
    need(seconds(proof["future_fence"]["created_at"]) <= seconds(rows[0]["started_at"]),
         "FENCE_BEFORE_OBSERVATIONS")
    return proof


def retained_normal(record):
    env = record.get(FIELD)
    need(type(env) is dict and set(env) == {
        "schema", "original", "plan", "stage", "approval_sha256", "future_fence",
        "manager_receipt", "artifacts"}, "NORMAL_ENVELOPE")
    original = env["original"]
    normal_original(original)
    ph = validate_plan(env["plan"])
    need(env["schema"] == SCHEMA
         and env["plan"]["original_normal_sha256"] == digest(canonical(original))
         and env["stage"] in {"PLANNED", "FENCED", "PENDING", "RETIRED"},
         "NORMAL_PLAN")
    allowed = {"state", "lease_until", "updated_at", "events"}
    need(set(record) == set(original) | {FIELD}
         and all(exact(record[k], original[k]) for k in original if k not in allowed),
         "NORMAL_ORIGINAL_MUTATED")
    prior, events = original.get("events", []), record.get("events", [])
    need(type(events) is list and len(prior) <= len(events) <= len(prior) + 32
         and exact(events[:len(prior)], prior)
         and all(e.get("event") in {"resource_absence_plan", "resource_absence_fenced",
             "resource_absence_pending", "resource_absence_retired"} for e in events[len(prior):]),
         "NORMAL_EVENTS")
    if env["stage"] == "PLANNED":
        need(env["approval_sha256"] is None and env["future_fence"] is None,
             "PREMATURE_FENCE")
    else:
        need(env["approval_sha256"] == ph, "EXACT_PLAN_APPROVAL")
        validate_fence(env["future_fence"], env["plan"])
    if env["stage"] == "RETIRED":
        need(record["state"] == TERMINAL and record["lease_until"] == 0,
             "RETIRED_RESOURCE_STATE")
        reply = env["manager_receipt"]
        need(reply.get("final_receipt") is not None
             and reply.get("result", {}).get("retired") is True,
             "INDEPENDENT_FINAL_RECEIPT_REQUIRED")
        proof = validate_proof(reply["result"]["proof"], env["plan"])
        need(exact(proof["future_fence"], env["future_fence"]), "NORMAL_FENCE_JOIN")
    else:
        need(record["state"] == original["state"]
             and record["lease_until"] == original["lease_until"],
             "PENDING_RESOURCE_STATE")
    return record


def retained_manager(record):
    env = record.get(FIELD)
    need(record.get("phase") == PHASE and type(env) is dict and set(env) == {
        "schema", "original", "plan", "state", "attempts", "future_fence",
        "observations", "proof"}, "MANAGER_ENVELOPE")
    original = env["original"]
    need(env["schema"] == SCHEMA and original.get("phase") == "bound"
         and set(record) == set(original) | {FIELD}
         and all(exact(record[k], original[k]) for k in original
                 if k not in {"phase", "updated_at"}), "MANAGER_ORIGINAL_MUTATED")
    validate_plan(env["plan"])
    validate_fence(env["future_fence"], env["plan"])
    need(env["state"] in {"FENCED", "PENDING", "RETIRED"}
         and type(env["attempts"]) is int and 1 <= env["attempts"] <= LIMITS["max_inspections"]
         and type(env["observations"]) is list and len(env["observations"]) <= 32,
         "MANAGER_PROGRESS")
    if env["state"] == "RETIRED":
        proof = validate_proof(env["proof"], env["plan"])
        need(exact(proof["future_fence"], env["future_fence"]), "MANAGER_FENCE_JOIN")
    else:
        need(env["proof"] is None, "PENDING_NO_PROOF")
    return record


def public_manager(record):
    retained_manager(record)
    env = record[FIELD]
    return {"schema": SCHEMA, "plan_sha256": validate_plan(env["plan"]),
            "retired": env["state"] == "RETIRED", "scope": clone(env["plan"]["scope"]),
            "proof": clone(env["proof"]), "future_fence": clone(env["future_fence"]),
            "observations": clone(env["observations"]), "attempts": env["attempts"],
            "provider_mutation_attempts": 0, "pre_science_asserted": False,
            "scientific_state_unchanged": "unknown",
            "original_request_must_not_be_replayed": True}
