"""Retirement-only, source-bound first-PUT failure proof for CPU600 v1.

Pure metadata validation. No provider, dispatcher, database, file writer,
continuation, cancellation, allocation, or scientific execution authority.
The separate v1 continuation predicate and legacy ABI table are not extended.
"""
import copy
import re

import stage_phase_receipts as phases
from stage_failure_evidence import ContinuationError, PREFIX, canonical, digest, need

ABI_NAME = "private-cpu600-chunk256-first-put-closed-observation-v2"
FAILURE_SCHEMA = "hepta-colab-source-bound-pre-science-failure-v2"
RETIREMENT_SCHEMA = "hepta-colab-pre-science-runtime-absence-v2"
TAIL_LANGUAGE = "closed-status-observation-2-or-4-or-5-v2"
PRIVATE_SCHEMA = "hepta-colab-private-inputs-cpu600-v1"
PINS = {
    "hepta_colab.py": "88cd82b7cf72fe78644b87246a14e0b123224358f9d6f53a560eb3fef0d9a00c",
    "remote_runner.py": "80b94654b31fb659a1468f4ffa634ce31f99f13308275684da6c0ed74fa37171",
    "colab_private_protocol.py": "c0b0e80b5441697b507425872ba8c7ca3fc1e0751b1f682f13ffc44458a38aae",
    "colab_private_cpu600.py": "1c300b275fdf0d75d5e25fb012caa829a3979dddd90ba6cee50cc8f4fc5f94c9",
    "resource_profiles.py": "c1ce19614cdf869abb19f77b4bede6c49fb6dffc5a859eb44a6a960065fe97fa",
    "stage_phase_receipts.py": "0d7a935f3ff89a6fdf796e14d2b2225ccca4a421115f283daf455528ed9504c4",
    "stage_upload_diagnostics.py": "16a44081f282c8ce38eb0a68d7c1c86cc850fea8aab1a668954b4eab5ac4edb5",
}
PROCESS_PROFILE = {
    "name": "private-cpu-process-600-as16g-v1", "wall_seconds": 600,
    "cpu_soft_seconds": 550, "cpu_hard_seconds": 560,
    "address_space_bytes": 16 << 30, "file_bytes": 4 << 20,
    "nofile": 64, "core_bytes": 0, "nice": 15, "affinity_count": 1,
    "scope": "scientific-child-process", "cgroup_enforced": False,
    "aggregate_memory_or_CPU_quota_claimed": False,
}
RESOURCE_CONTRACT = {
    "schema": "hepta-colab-resource-private-v1",
    "name": "private-ml-cpu600-as16g-art96m-v1",
    "limits": {"max_wall_seconds": 600, "max_artifact_bytes": 96 << 20,
               "max_output_bytes": 8 << 20, "max_work_file_bytes": 4 << 20},
    "sha256": "5262a4deef15c0351b85daf87ff8afea07fc8582ce7f865f4adcae45cf7bf625",
}
ABI = {"name": ABI_NAME, "failure_schema": FAILURE_SCHEMA,
       "private_schema": PRIVATE_SCHEMA, "source_pins": PINS,
       "process_profile": PROCESS_PROFILE, "resource_contract": RESOURCE_CONTRACT,
       "failure_path": "first_256KiB_archive_put_raises_ReadTimeout",
       "prefix_records": 24, "tail_language": TAIL_LANGUAGE,
       "continuation_authorized": False}
HEX = re.compile(r"[0-9a-f]{64}\Z")
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,119}\Z")
PUT_ERROR = {"error": {"module": "requests.exceptions", "class": "ReadTimeout"}}
OPEN_ERROR = {"error": {"module": "__main__", "class": "IntegrityError"}}
REFRESH_ERRORS = (PUT_ERROR, OPEN_ERROR,
                  {"error": {"module": "builtins", "class": "FileNotFoundError"}})
FAILURE_FIELDS = {
    "schema", "binding", "phase_bytes", "phase_sha256", "phase_records",
    "last_record_sha256", "failure_phase", "failure",
    "scientific_wrapper_not_reached_by_original_invocation", "partial_upload_absence_inferred",
    "source_abi", "source_abi_sha256", "tail_language", "prefix_records",
    "observation_segments", "initial_refresh_error",
}


def is_selected(contract):
    return type(contract) is dict and contract.get("schema") == PRIVATE_SCHEMA


def _hex(value):
    return isinstance(value, str) and HEX.fullmatch(value) is not None


def _same(a, b):
    # JSON identity, including bool versus int, follows the pinned protocols.
    try:
        return canonical(a) == canonical(b)
    except (ValueError, TypeError):
        return False


def _protocol(value):
    need(type(value) is dict and set(value) == {
        "schema", "archive", "process_profile", "protocol_sha256"}
        and is_selected(value) and value["protocol_sha256"] == PINS["colab_private_cpu600.py"]
        and _same(value["process_profile"], PROCESS_PROFILE), "STAGE600_PRIVATE_PROTOCOL")
    archive = value["archive"]
    need(type(archive) is dict and set(archive) == {"bytes", "sha256"}
        and type(archive["bytes"]) is int and 0 < archive["bytes"] <= 9 << 20
        and _hex(archive["sha256"]), "STAGE600_ARCHIVE_IDENTITY")


def validate_contract(value):
    need(type(value) is dict and set(value) == {
        "schema", "router_binding", "manifest_sha256", "files", "total_bytes",
        "archive", "process_profile", "protocol_sha256"}, "STAGE600_PRIVATE_FIELDS")
    _protocol({k: value[k] for k in ("schema", "archive", "process_profile", "protocol_sha256")})
    binding = value["router_binding"]
    need(type(binding) is dict and set(binding) == {"task_id", "intent_sha256", "account_identity_sha256"}
        and isinstance(binding["task_id"], str) and 0 < len(binding["task_id"].encode()) <= 256
        and _hex(binding["intent_sha256"]) and _hex(binding["account_identity_sha256"])
        and _hex(value["manifest_sha256"]), "STAGE600_ROUTER_BINDING")
    files = value["files"]
    need(type(files) is list and 1 <= len(files) <= 16, "STAGE600_FILE_COUNT")
    names, total = set(), 0
    for row in files:
        need(type(row) is dict and set(row) == {"name", "bytes", "sha256"}
             and isinstance(row["name"], str) and NAME.fullmatch(row["name"])
             and row["name"] not in names and row["name"] not in {
                 "manifest.json", "hepta-input-attestation.json", "hepta-process-resources.json"}
             and type(row["bytes"]) is int and 0 < row["bytes"] <= 4 << 20
             and _hex(row["sha256"]), "STAGE600_FILE_IDENTITY")
        names.add(row["name"])
        total += row["bytes"]
    need(type(value["total_bytes"]) is int and value["total_bytes"] == total <= 8 << 20,
         "STAGE600_TOTAL_BYTES")
    return value


def pins_for_job(job):
    private = job.get("private_input")
    need(type(private) is dict, "STAGE600_PRIVATE_JOB_REQUIRED")
    contract = validate_contract(private.get("contract"))
    capture = {"schema": phases.SCHEMA, "adapter_source_sha256": PINS["hepta_colab.py"],
               "sink_source_sha256": PINS["stage_phase_receipts.py"]}
    need(_same(private.get("phase_capture"), capture)
         and job.get("runner_sha256") == PINS["remote_runner.py"]
         and type(job.get("wall_seconds")) is int and job["wall_seconds"] == 600,
         "STAGE600_ORIGINAL_SOURCE_ABI")
    return dict(PINS)


def profile_pair(job, profile_contract):
    private = job.get("private_input")
    selected = type(private) is dict and is_selected(private.get("contract"))
    if selected:
        pins_for_job(job)
        need(_same(profile_contract, RESOURCE_CONTRACT), "STAGE600_PROFILE_PAIR")
    else:
        need(profile_contract is None, "STAGE_ABSENCE_PRIVATE_PROFILE_REQUIRED")


def router_private_contract(record):
    intent = record.get("intent", {})
    need(type(intent) is dict and intent.get("accelerator") == "cpu"
         and type(intent.get("timeout")) is int and intent["timeout"] == 600
         and intent.get("requested_provider") == "colab"
         and intent.get("colab_resource_profile") == RESOURCE_CONTRACT["name"]
         and _same(intent.get("colab_resource_contract"), RESOURCE_CONTRACT),
         "STAGE600_ROUTER_RESOURCE_PAIR")
    _protocol(intent.get("colab_private_input_protocol"))
    expected = copy.deepcopy(intent["colab_private_input_protocol"])
    expected.update(router_binding={"task_id": record.get("request_id"),
            "intent_sha256": record.get("digest"),
            "account_identity_sha256": record.get("account_identity_sha256")},
        manifest_sha256=intent.get("private_input_manifest_sha256"),
        files=intent.get("private_input_files"), total_bytes=intent.get("private_input_total_bytes"))
    return validate_contract(expected)


def _segments(rows, initial_error):
    """Consume whole closed status calls; never infer from count parity."""
    segments, seen, pos = [], {canonical(initial_error)}, 0
    steps = lambda part: tuple((r["phase"], r["transition"]) for r in part)
    while pos < len(rows):
        if steps(rows[pos:pos + 2]) == (("provider_open", "ENTER"), ("provider_open", "RAISE")):
            need(rows[pos + 1]["details"] == OPEN_ERROR, "STAGE600_UNKNOWN_OPEN_ERROR")
            segments.append({"kind": "closed_open_failure", "records": 2, "error": copy.deepcopy(OPEN_ERROR)})
            pos += 2
            continue
        need(steps(rows[pos:pos + 2]) == (("provider_open", "ENTER"), ("provider_open", "RETURN")),
             "STAGE600_UNKNOWN_OBSERVATION_TAIL")
        at = pos + 2
        error = None
        if at < len(rows) and steps(rows[at:at + 1]) == (("refresh_error_observed", "OBSERVED"),):
            error = rows[at]["details"]
            need(error in REFRESH_ERRORS and canonical(error) not in seen,
                 "STAGE600_UNKNOWN_OR_DUPLICATE_REFRESH_ERROR")
            seen.add(canonical(error))
            at += 1
        need(steps(rows[at:at + 2]) == (("provider_disconnect", "ENTER"), ("provider_disconnect", "RETURN")),
             "STAGE600_OBSERVATION_UNCLOSED")
        item = {"kind": "closed_refresh_error" if error is not None else "closed_status_observation",
                "records": 5 if error is not None else 4}
        if error is not None:
            item["error"] = copy.deepcopy(error)
        segments.append(item)
        pos = at + 2
    return segments


def _validate_segments(value, initial_error):
    need(type(value) is list and len(value) <= 52, "STAGE600_SEGMENT_SCHEMA")
    seen, count = {canonical(initial_error)}, 24
    for row in value:
        need(type(row) is dict, "STAGE600_SEGMENT_SCHEMA")
        kind = row.get("kind")
        required = {"kind", "records"} | ({"error"} if kind != "closed_status_observation" else set())
        need(set(row) == required and type(row.get("records")) is int, "STAGE600_SEGMENT_SCHEMA")
        if kind == "closed_status_observation":
            need(row["records"] == 4, "STAGE600_SEGMENT_LENGTH")
        elif kind == "closed_open_failure":
            need(row["records"] == 2 and row["error"] == OPEN_ERROR, "STAGE600_SEGMENT_OPEN_ERROR")
        elif kind == "closed_refresh_error":
            error = row["error"]
            need(row["records"] == 5 and error in REFRESH_ERRORS and canonical(error) not in seen,
                 "STAGE600_SEGMENT_REFRESH_ERROR")
            seen.add(canonical(error))
        else:
            need(False, "STAGE600_SEGMENT_UNKNOWN")
        count += row["records"]
    return count


def validate_failure(job, raw):
    need(job.get("state") == "unknown" and type(job.get("submit_attempts")) is int
         and job["submit_attempts"] == 1 and not job.get("cancel_requested_at")
         and job.get("receipt") is None and job.get("manifest") is None,
         "STAGE600_ORIGINAL_STATE")
    pins_for_job(job)
    try:
        binding = phases._binding(job, job["private_input"]["phase_capture"])
        rows = phases.decode_prefix(raw, binding)
    except (ValueError, KeyError, TypeError):
        raise ContinuationError("STAGE600_PHASE_CHAIN_INVALID") from None
    need(tuple((r["phase"], r["transition"]) for r in rows[:24]) == PREFIX,
         "STAGE600_FIRST_PUT_PATH_NOT_PROVEN")
    need(rows[19]["details"] == rows[20]["details"] == PUT_ERROR,
         "STAGE600_NESTED_PUT_EXCEPTION")
    initial = rows[21]["details"]
    need(initial in REFRESH_ERRORS, "STAGE600_INITIAL_REFRESH_ERROR")
    stack = []
    for row in rows:
        if row["transition"] == "ENTER":
            stack.append(row["record_sha256"])
        elif row["transition"] in ("RETURN", "RAISE"):
            need(bool(stack) and stack.pop() == row["enter_sha256"], "STAGE600_CALL_NESTING")
    need(not stack, "STAGE600_OPEN_CALL")
    segments = _segments(rows[24:], initial)
    proof = {"schema": FAILURE_SCHEMA, "binding": binding,
        "phase_bytes": len(raw), "phase_sha256": digest(raw), "phase_records": len(rows),
        "last_record_sha256": rows[-1]["record_sha256"], "failure_phase": "first_archive_put",
        "failure": copy.deepcopy(PUT_ERROR),
        "scientific_wrapper_not_reached_by_original_invocation": True,
        "partial_upload_absence_inferred": False,
        "source_abi": ABI_NAME, "source_abi_sha256": digest(canonical(ABI)),
        "tail_language": TAIL_LANGUAGE, "prefix_records": 24,
        "observation_segments": segments, "initial_refresh_error": copy.deepcopy(initial)}
    validate_public_failure(proof, binding)
    return proof


def validate_public_failure(value, binding):
    """Validate manager's bounded summary; raw canonical proof stays retained."""
    need(type(value) is dict and set(value) == FAILURE_FIELDS and value["schema"] == FAILURE_SCHEMA
        and value["binding"] == binding and value["source_abi"] == ABI_NAME
        and value["source_abi_sha256"] == digest(canonical(ABI))
        and value["tail_language"] == TAIL_LANGUAGE
        and type(value["prefix_records"]) is int and value["prefix_records"] == 24,
        "STAGE600_FAILURE_SUMMARY_ABI")
    need(type(value["phase_bytes"]) is int and 0 < value["phase_bytes"] <= phases.MAX_BYTES
        and _hex(value["phase_sha256"]) and _hex(value["last_record_sha256"])
        and type(value["phase_records"]) is int and 24 <= value["phase_records"] <= phases.MAX_RECORDS
        and value["failure_phase"] == "first_archive_put" and value["failure"] == PUT_ERROR
        and value["initial_refresh_error"] in REFRESH_ERRORS
        and value["scientific_wrapper_not_reached_by_original_invocation"] is True
        and value["partial_upload_absence_inferred"] is False,
        "STAGE600_FAILURE_SUMMARY_FIELDS")
    need(_validate_segments(value["observation_segments"], value["initial_refresh_error"])
         == value["phase_records"], "STAGE600_FAILURE_SUMMARY_COUNT")


def receipt_source_pins(scope, failure, private):
    validate_contract(private)
    need(type(failure) is dict and type(failure.get("binding")) is dict, "STAGE600_RECEIPT_ABI")
    binding = failure["binding"]
    capture = {"schema": phases.SCHEMA, "adapter_source_sha256": PINS["hepta_colab.py"],
               "sink_source_sha256": PINS["stage_phase_receipts.py"]}
    need(binding.get("capture_policy") == capture
        and scope.get("runner_sha256") == binding.get("runner_sha256") == PINS["remote_runner.py"]
        and binding.get("private_protocol_sha256") == PINS["colab_private_cpu600.py"],
        "STAGE600_RECEIPT_ABI")
    validate_public_failure(failure, binding)
    return dict(PINS)
