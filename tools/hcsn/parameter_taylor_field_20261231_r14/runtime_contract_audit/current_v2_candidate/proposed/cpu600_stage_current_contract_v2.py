"""Exact CPU600 partial-upload retirement contract; no provider authority.

New versioned gate only. The existing timeout60/private-v1 gates are untouched.
A resource closure never changes the original scientific job or its receipts.
"""
import hashlib
import json
import re
from datetime import datetime, timezone

PHASE = "cpu600_stage_close_current_v2"
FIELD = "cpu600_stage_close_current_v2"
TERMINAL = "CLOSED_CPU600_PRE_SCIENCE_CURRENT_V2"
SCHEMA = "hepta-colab-cpu600-stage-close-current-v2"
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
PREFIX = (
    ("provider_open", "ENTER"), ("provider_open", "RETURN"),
    ("local_dispatch_claimed", "OBSERVED"),
    ("claim_absence_check", "ENTER"), ("claim_absence_check", "RETURN"),
    ("prepare_execute", "ENTER"), ("prepare_execute", "RETURN"),
    ("prepare_disconnect", "ENTER"), ("prepare_disconnect", "RETURN"),
    ("claim_verify", "ENTER"), ("claim_verify", "RETURN"),
    ("local_archive_verify", "ENTER"), ("local_archive_verify", "RETURN"),
    ("archive_upload", "ENTER"), ("upload_claim_verify", "ENTER"),
    ("upload_claim_verify", "RETURN"), ("archive_absence_check", "ENTER"),
    ("archive_absence_check", "RETURN"),
)
TAIL = (("provider_open", "ENTER"), ("provider_open", "RETURN"),
        ("provider_disconnect", "ENTER"), ("provider_disconnect", "RETURN"))
LIMITS = {"seconds": 600, "read_bytes": 33554432, "write_bytes": 8388608,
          "provider_calls": 24, "json_bytes": 1048576,
          "max_inspections": 16}
ALLOWED = {"unassign_max": 1, "execute": 0, "upload": 0, "allocation": 0,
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
         and "cpu600_stage_close_v1" not in record
         and record.get("provider") == "colab"
         and record.get("state") == "RECONCILIATION_REQUIRED"
         and not record.get("outputs") and record.get("artifact_manifest") == {},
         "ORIGINAL_NORMAL_STATE")
    rid = record.get("request_id")
    need(type(rid) is str and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", rid),
         "REQUEST_ID")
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


def failure(job, raw, diagnostics, phase_api):
    """Reuses the pinned original chain decoder; no missing-event inference."""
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
    need(24 <= len(rows) <= 128, "PHASE_COUNT")
    steps = [(r["phase"], r["transition"]) for r in rows]
    need(tuple(steps[:18]) == PREFIX, "FAILURE_PREFIX")
    position = 18
    while steps[position:position + 2] == [("archive_put", "ENTER"), ("archive_put", "RETURN")]:
        position += 2
        need(position < len(rows), "UPLOAD_FAILURE_REQUIRED")
    need(steps[position:position + 6] == [
        ("archive_put", "ENTER"), ("archive_put", "RAISE"),
        ("archive_upload", "RAISE"), ("refresh_error_observed", "OBSERVED"),
        ("provider_disconnect", "ENTER"), ("provider_disconnect", "RETURN")],
        "FAILURE_PATH_UNPROVEN")
    need(exact(rows[position + 1]["details"], rows[position + 2]["details"]),
         "NESTED_EXCEPTION_JOIN")
    tail = steps[position + 6:]
    need(len(tail) % 4 == 0 and all(tuple(tail[i:i + 4]) == TAIL
                                  for i in range(0, len(tail), 4)), "POST_FAILURE_EFFECT_UNKNOWN")
    enters = [r["record_sha256"] for r in rows if r["transition"] == "ENTER"]
    ends = [r["enter_sha256"] for r in rows if r["transition"] in ("RETURN", "RAISE")]
    need(len(enters) == len(set(enters)) == len(ends) == len(set(ends))
         and set(enters) == set(ends), "PHASE_UNCLOSED")
    need(all(exact(r["binding"], binding) for r in rows), "PHASE_TYPED_BINDING")
    need(all(rows[i]["observed_monotonic_ns"] >= rows[i-1]["observed_monotonic_ns"]
             for i in range(1, len(rows))), "PHASE_TIME_ORDER")
    d = diagnostics
    need(type(d) is dict and set(d) == {
        "schema", "binding", "archive", "chunk", "diagnostic_source_sha256", "error",
        "method", "network_timeouts_seconds", "observed_monotonic_ns", "observed_wall_ns",
        "operation", "remote_effect_outcome", "retry_authorized", "scientific_dispatch_authorized"},
        "UPLOAD_DIAGNOSTIC_FIELDS")
    need(d["schema"] == "hepta-colab-private-upload-error-v1"
         and exact(d["binding"], binding)
         and exact(d["archive"], job["private_input"]["contract"]["archive"])
         and d["diagnostic_source_sha256"] == PINS["stage_upload_diagnostics.py"]
         and d["method"] == "PUT" and d["operation"] == "archive_put"
         and exact(d["network_timeouts_seconds"], {"connect": 10, "read": 30})
         and d["remote_effect_outcome"] == "unknown" and d["retry_authorized"] is False
         and d["scientific_dispatch_authorized"] is False, "UPLOAD_DIAGNOSTIC_JOIN")
    index = (position - 18) // 2
    offset, size = index * 262144, d["archive"]["bytes"]
    need(offset < size, "UPLOAD_CHUNK_RANGE")
    amount = min(262144, size - offset)
    marker = None if size <= 262144 else (-1 if offset + amount == size else index + 1)
    need(exact(d["chunk"], {"offset": offset, "bytes": amount, "marker": marker}),
         "UPLOAD_CHUNK_JOIN")
    need(all(type(d[k]) is int and rows[position][k] <= d[k] <= rows[position + 1][k]
             for k in ("observed_monotonic_ns", "observed_wall_ns")), "UPLOAD_TIME_JOIN")
    graph = d["error"]
    need(type(graph) is dict and set(graph) == {
        "nodes", "edges", "exception_text_retained", "request_or_response_data_retained",
        "scope", "traceback_retained", "truncated"}
         and graph["scope"] == "typed_exception_links_only"
         and all(graph[k] is False for k in ("exception_text_retained",
             "request_or_response_data_retained", "traceback_retained", "truncated")),
         "DIAGNOSTIC_PRIVACY_SHAPE")
    need(type(graph["nodes"]) is list and 1 <= len(graph["nodes"]) <= 8
         and type(graph["edges"]) is list and len(graph["edges"]) <= 32, "ERROR_GRAPH_CAP")
    for i, node in enumerate(graph["nodes"]):
        need(set(node) == {"class", "index", "module", "suppress_context"}
             and type(node["index"]) is int and node["index"] == i
             and type(node["suppress_context"]) is bool
             and all(type(node[k]) is str and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.]{0,127}", node[k])
                     for k in ("class", "module")), "ERROR_GRAPH_NODE")
    for edge in graph["edges"]:
        need(set(edge) == {"from", "to", "relation"}
             and all(type(edge[k]) is int and 0 <= edge[k] < len(graph["nodes"]) for k in ("from", "to"))
             and type(edge["relation"]) is str
             and re.fullmatch(r"context|cause|exception_arg_[0-7]", edge["relation"]), "ERROR_GRAPH_EDGE")
    root = {k: graph["nodes"][0][k] for k in ("module", "class")}
    need(exact(root, rows[position + 1]["details"]["error"]), "PRIMARY_DIAGNOSTIC_JOIN")
    return {"binding": binding, "phase_bytes": len(raw), "phase_sha256": digest(raw),
            "phase_records": len(rows), "last_record_sha256": rows[-1]["record_sha256"],
            "successful_puts": index, "failed_put_ordinal": index + 1,
            "original_primary": root, "refresh_error": rows[position + 3]["details"]["error"],
            "diagnostic_sha256": digest(canonical(d)),
            "scientific_wrapper_not_reached_by_original_invocation": True,
            "partial_upload_absence_inferred": False, "historical_remote_effect": "unknown"}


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
        "failure", "source_files", "input_files", "limits", "allowed_effects"},
        "PLAN_FIELDS")
    need(plan["schema"] == SCHEMA and exact(plan["limits"], LIMITS)
         and exact(plan["allowed_effects"], ALLOWED)
         and plan["failure"].get("scientific_wrapper_not_reached_by_original_invocation") is True
         and plan["failure"].get("partial_upload_absence_inferred") is False,
         "PLAN_BOUNDARIES")
    return digest(canonical(plan))


def validate_proof(proof, plan):
    ph = validate_plan(plan)
    need(type(proof) is dict and set(proof) == {
        "schema", "plan_sha256", "scope", "mode", "observations", "unassign_intent",
        "unassign_observation", "original_rechecked", "current_endpoint_absent",
        "scientific_state_unchanged", "historical_remote_effect", "original_request_must_not_be_replayed"},
        "PROOF_FIELDS")
    need(proof["schema"] == SCHEMA and proof["plan_sha256"] == ph
         and exact(proof["scope"], plan["scope"])
         and proof["original_rechecked"] is True and proof["current_endpoint_absent"] is True
         and proof["scientific_state_unchanged"] == "unknown"
         and proof["historical_remote_effect"] == "unknown"
         and proof["original_request_must_not_be_replayed"] is True, "PROOF_BOUNDARY")
    rows = proof["observations"]
    need(type(rows) is list and len(rows) == 2, "ABSENCE_PAIR_REQUIRED")
    for row in rows:
        validate_observation(row, plan["scope"], rows[-1]["observed_at"])
        need(row["present"] is False, "ENDPOINT_NOT_ABSENT")
    need(seconds(rows[1]["started_at"]) - seconds(rows[0]["observed_at"]) >= 2,
         "ABSENCE_SEPARATION")
    intent = proof["unassign_intent"]
    if intent is None:
        need(proof["mode"] == "ALREADY_ABSENT" and proof["unassign_observation"] is None,
             "ABSENT_NO_MUTATION")
    else:
        need(proof["mode"] == "NORMAL_RELEASE_THEN_ABSENT"
             and intent.get("submit_attempts") == 1 and type(intent.get("submit_attempts")) is int
             and intent.get("endpoint") == plan["scope"]["endpoint"]
             and intent.get("plan_sha256") == ph
             and type(intent.get("preconditions_sha256")) is str
             and HEX.fullmatch(intent["preconditions_sha256"]), "RELEASE_INTENT")
        # A crash after intent but before its response stays unknown; two independent
        # typed absence observations can close the resource, not its historical effect.
        need(proof["unassign_observation"] is None or
             proof["unassign_observation"].get("effect") == "unassign", "RELEASE_OBSERVATION")
    return proof


def retained_normal(record):
    env = record.get(FIELD)
    need(type(env) is dict and set(env) == {"schema", "original", "plan", "stage",
         "approval_sha256", "manager_receipt", "artifacts"}, "NORMAL_ENVELOPE")
    original = env["original"]
    normal_original(original)
    ph = validate_plan(env["plan"])
    need(env["schema"] == SCHEMA and env["plan"]["original_normal_sha256"] == digest(canonical(original))
         and env["stage"] in {"PLANNED", "REQUESTED", "PENDING", "CLOSED"}, "NORMAL_PLAN")
    allowed = {"state", "lease_until", "updated_at", "events"}
    need(set(record) == set(original) | {FIELD}
         and all(exact(record[k], original[k]) for k in original if k not in allowed),
         "NORMAL_ORIGINAL_MUTATED")
    prior, events = original.get("events", []), record.get("events", [])
    need(type(events) is list and len(prior) <= len(events) <= len(prior) + 32
         and exact(events[:len(prior)], prior)
         and all(e.get("event") in {"cpu600_close_plan", "cpu600_close_requested",
             "cpu600_close_pending", "cpu600_close_terminal"} for e in events[len(prior):]),
         "NORMAL_EVENTS")
    if env["stage"] == "PLANNED":
        need(env["approval_sha256"] is None, "PREMATURE_APPROVAL")
    else:
        need(env["approval_sha256"] == ph, "EXACT_PLAN_APPROVAL")
    if env["stage"] == "CLOSED":
        need(record["state"] == TERMINAL and record["lease_until"] == 0,
             "CLOSED_RESOURCE_STATE")
        reply = env["manager_receipt"]
        need(reply.get("final_receipt") is not None and reply.get("result", {}).get("closed") is True,
             "INDEPENDENT_FINAL_RECEIPT_REQUIRED")
        validate_proof(reply["result"]["proof"], env["plan"])
    else:
        need(record["state"] == original["state"]
             and record["lease_until"] == original["lease_until"], "PENDING_RESOURCE_STATE")
    return record


def retained_manager(record):
    env = record.get(FIELD)
    need(record.get("phase") == PHASE and type(env) is dict
         and set(env) == {"schema", "original", "plan", "state", "attempts",
                         "unassign_intent", "unassign_observation", "observations", "proof"},
         "MANAGER_ENVELOPE")
    original = env["original"]
    need(env["schema"] == SCHEMA and original.get("phase") == "bound"
         and set(record) == set(original) | {FIELD}
         and all(exact(record[k], original[k]) for k in original if k not in {"phase", "updated_at"}),
         "MANAGER_ORIGINAL_MUTATED")
    ph = validate_plan(env["plan"])
    need(env["state"] in {"PENDING", "CLOSED"} and type(env["attempts"]) is int
         and 1 <= env["attempts"] <= LIMITS["max_inspections"]
         and type(env["observations"]) is list and len(env["observations"]) <= 32,
         "MANAGER_PROGRESS")
    if env["unassign_intent"] is not None:
        i = env["unassign_intent"]
        need(i.get("plan_sha256") == ph and i.get("submit_attempts") == 1
             and type(i.get("submit_attempts")) is int
             and i.get("endpoint") == env["plan"]["scope"]["endpoint"], "ONE_RELEASE_INTENT")
    if env["state"] == "CLOSED":
        validate_proof(env["proof"], env["plan"])
    else:
        need(env["proof"] is None, "PENDING_NO_PROOF")
    return record


def public_manager(record):
    retained_manager(record)
    env = record[FIELD]
    return {"schema": SCHEMA, "plan_sha256": validate_plan(env["plan"]),
            "closed": env["state"] == "CLOSED", "scope": clone(env["plan"]["scope"]),
            "proof": clone(env["proof"]), "unassign_intent": clone(env["unassign_intent"]),
            "unassign_observation": clone(env["unassign_observation"]),
            "observations": clone(env["observations"]), "attempts": env["attempts"],
            "scientific_state_unchanged": "unknown", "original_request_must_not_be_replayed": True}

