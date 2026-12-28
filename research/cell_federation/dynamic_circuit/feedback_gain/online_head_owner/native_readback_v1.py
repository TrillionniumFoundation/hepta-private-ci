"""Independent readback of one actual Rust builder result; no grant is issued."""
from dataclasses import dataclass

from research.cell_federation.memory_router_adapter.io_bound import MAX_CONTROL, read_bounded
from research.cell_federation.memory_router_adapter.records import MAX_ARTIFACT_BYTES, decoded, digest, require

APIS = ("artifact_from_bytes", "port_from_bytes", "head_edit_bound", "raw_predict_q12", "feedback_gain")
EVENTS = ("begin", "attachment", "api_request", "api_return", "endpoint_bound", "outcome")


def integer(value, low=0, high=2**128-1):
    return type(value) is int and low <= value <= high


def fields(value, names, reason):
    require(type(value) is dict and set(value) == set(names), reason)


@dataclass(frozen=True)
class Readback:
    result: dict
    result_bytes: bytes
    journal_bytes: bytes
    events: tuple
    calls: tuple
    attachments: dict
    endpoints: dict


def inspect(directory, expected_request, execution_id):
    result_raw = read_bounded(directory/"RESULT.json", MAX_CONTROL)
    result = decoded(result_raw)
    fields(result, ("schema", "execution_id", "outcome", "counters", "journal",
        "counts_scope", "ordinary_execute_runtime_receipt", "authority_granted_by_builder"),
        "result_fields")
    require(result["schema"] == "hepta.editable-feedback.builder.result.v1"
            and result["execution_id"] == execution_id
            and result["counts_scope"] == "explicit_public_computational_methods"
            and result["ordinary_execute_runtime_receipt"] is None
            and result["authority_granted_by_builder"] is False, "result_identity_or_scope")
    require(read_bounded(directory/"REQUEST.raw", 65536) == expected_request, "actual_request_changed")
    request = decoded(expected_request, 65536)
    manifest = result["journal"]
    fields(manifest, ("path", "records", "bytes", "sha256"), "journal_manifest_fields")
    require(manifest["path"] == "EVENTS.jsonl" and integer(manifest["records"], 2, 48)
            and integer(manifest["bytes"], 1, MAX_CONTROL), "journal_manifest_budget")
    journal = read_bounded(directory/"EVENTS.jsonl", manifest["bytes"])
    require(len(journal) == manifest["bytes"] and digest(journal) == manifest["sha256"],
            "journal_digest_or_length")

    lines = journal.splitlines(keepends=True)
    require(len(lines) == manifest["records"] and all(line.endswith(b"\n")
            and len(line) <= 65536 for line in lines), "journal_records_or_lines")
    records, calls, attachments, endpoints = [], [], {}, {}
    counts = {api: dict(requests=0, returns=0, successes=0) for api in APIS}
    pending, previous_time = None, -1
    for index, line in enumerate(lines):
        record = decoded(line, 65536)
        fields(record, ("schema", "execution_id", "sequence", "elapsed_ns", "event", "data"),
               "event_fields")
        require(record["schema"] == "hepta.editable-feedback.builder.event.v1"
                and record["execution_id"] == execution_id
                and type(record["sequence"]) is int and record["sequence"] == index
                and integer(record["elapsed_ns"], max(0, previous_time))
                and record["event"] in EVENTS, "event_identity_order_or_time")
        previous_time = record["elapsed_ns"]
        event, data = record["event"], record["data"]
        require(type(data) is dict, "event_data_object")
        require(event == "begin" if index == 0 else event != "begin", "unique_begin")
        require(event == "outcome" if index == len(lines)-1 else event != "outcome", "unique_last_outcome")
        if pending is not None:
            require(event == "api_return", "request_requires_immediate_return")
        if event == "begin":
            require(data == dict(request_bytes=len(expected_request),
                request_sha256=digest(expected_request), max_records=48,
                max_line_bytes=65536, max_journal_bytes=MAX_CONTROL), "begin_binding")
        elif event == "attachment":
            fields(data, ("path", "bytes", "sha256"), "attachment_fields")
            name = data["path"]
            allowed = {role+suffix for role in ("initial", "active", "candidate")
                       for suffix in (".artifact.bin", ".manifest.json")}
            require(type(name) is str and name in allowed and name not in attachments,
                    "attachment_name_or_duplicate")
            limit = MAX_ARTIFACT_BYTES if name.endswith(".bin") else 32768
            require(integer(data["bytes"], 1, limit), "attachment_size")
            raw = read_bounded(directory/name, data["bytes"])
            require(len(raw) == data["bytes"] and digest(raw) == data["sha256"],
                    "attachment_binding")
            attachments[name] = (data, raw)
        elif event == "endpoint_bound":
            role = data.get("role")
            require(type(role) is str and role in ("initial", "active", "candidate")
                    and role not in endpoints, "endpoint_role_or_duplicate")
            endpoints[role] = data
        elif event == "api_request":
            fields(data, ("call_id", "api", "input"), "api_request_fields")
            api, call_id = data["api"], data["call_id"]
            require(type(api) is str and api in APIS and type(call_id) is int
                    and call_id == len(calls) and type(data["input"]) is dict, "api_request_order")
            counts[api]["requests"] += 1
            pending = (data, record["elapsed_ns"])
        elif event == "api_return":
            fields(data, ("call_id", "api", "call_wall_ns", "returned"), "api_return_fields")
            require(pending is not None, "return_without_request")
            issued, began = pending
            require(type(data["call_id"]) is int and data["call_id"] == issued["call_id"]
                    and data["api"] == issued["api"]
                    and integer(data["call_wall_ns"], 0, record["elapsed_ns"]-began),
                    "api_return_binding_or_time")
            returned = data["returned"]
            require(type(returned) is dict and type(returned.get("ok")) is bool, "api_return_shape")
            fields(returned, ("ok", "output") if returned["ok"] else ("ok", "error"),
                   "api_return_value_fields")
            require(type(returned["output"] if returned["ok"] else returned["error"])
                    is (dict if returned["ok"] else str), "api_return_value_type")
            counts[data["api"]]["returns"] += 1
            counts[data["api"]]["successes"] += int(returned["ok"])
            calls.append(dict(request=issued, response=data))
            pending = None
        elif event == "outcome":
            fields(data, ("outcome", "counters"), "outcome_fields")
            require(data["outcome"] == result["outcome"] and data["counters"] == result["counters"],
                    "outcome_result_mismatch")
        records.append(record)
    require(pending is None, "unmatched_request_completion_unknown")
    require(all(call["response"]["returned"]["ok"] for call in calls[:-1]),
            "public_call_after_failed_return")
    fields(result["counters"], APIS, "counter_api_fields")
    for api, actual in counts.items():
        counter = result["counters"][api]
        fields(counter, ("requests", "returns", "successes"), "counter_fields")
        require(all(integer(x, 0, 9) for x in counter.values()) and counter == actual,
                "actual_counter_mismatch")
    require(type(result["outcome"]) is dict
            and result["outcome"].get("owner_adoption_authorized") is False,
            "outcome_must_not_grant_authority")
    operation = request["payload"]["operation"]
    require(operation in ("anchor", "readout", "compare"), "request_operation")
    chains = dict(anchor=("artifact_from_bytes", "port_from_bytes", "raw_predict_q12", "feedback_gain"),
        readout=("artifact_from_bytes", "port_from_bytes", "raw_predict_q12"),
        compare=("artifact_from_bytes", "port_from_bytes", "feedback_gain",
                 "artifact_from_bytes", "port_from_bytes", "feedback_gain",
                 "head_edit_bound", "raw_predict_q12", "raw_predict_q12"))
    chain = chains[operation]
    require(tuple(call["request"]["api"] for call in calls) == chain[:len(calls)]
            and len(calls) <= len(chain), "actual_public_api_chain")
    status = result["outcome"].get("status")
    require(status in ("anchor_ready", "readout_ready", "ready", "alias",
                       "refused", "candidate_refused", "fatal"), "outcome_status")
    if status != "fatal":
        if operation != "compare":
            require(status == operation+"_ready" and len(calls) == len(chain)
                    and all(call["response"]["returned"]["ok"] for call in calls),
                    "single_requires_complete_success")
        elif status == "candidate_refused":
            require(len(calls) in (6, 7)
                    and calls[-1]["response"]["returned"]["ok"] is False
                    and calls[-1]["request"]["api"] in ("feedback_gain", "head_edit_bound"),
                    "candidate_refusal_requires_actual_failed_native_return")
        else:
            require(status in ("ready", "alias", "refused")
                    and len(calls) in ((9,) if status == "ready" else
                                      (7,) if status == "alias" else (7, 9))
                    and all(call["response"]["returned"]["ok"] for call in calls),
                    "comparison_requires_complete_observed_path")
    members = {entry.name for entry in directory.iterdir()}
    require(members == {"REQUEST.raw", "EVENTS.jsonl", "RESULT.json"} | set(attachments),
            "rust_output_members")
    return Readback(result, result_raw, journal, tuple(records), tuple(calls), attachments, endpoints)


def failed_prefix(directory, execution_id):
    """A read-only cost observation, never a substitute for complete validation."""
    counts = {api: dict(observed_requests=0, observed_returns=0, observed_successes=0)
              for api in APIS}
    note, pending = None, {}
    try:
        raw = read_bounded(directory/"EVENTS.jsonl", MAX_CONTROL)
        records = raw.splitlines(keepends=True)
        require(len(records) <= 48, "prefix_record_budget")
        for index, line in enumerate(records):
            require(line.endswith(b"\n") and len(line) <= 65536, "prefix_incomplete_line")
            item = decoded(line, 65536)
            require(item.get("execution_id") == execution_id
                    and type(item.get("sequence")) is int and item["sequence"] == index,
                    "prefix_identity_or_sequence")
            data = item.get("data", {})
            if item.get("event") == "api_request":
                api, call_id = data.get("api"), data.get("call_id")
                require(api in APIS and integer(call_id, 0, 8) and call_id not in pending,
                        "prefix_request_shape")
                counts[api]["observed_requests"] += 1
                pending[call_id] = api
            elif item.get("event") == "api_return":
                api, call_id = data.get("api"), data.get("call_id")
                require(pending.get(call_id) == api and api in APIS
                        and type(data.get("returned", {}).get("ok")) is bool, "prefix_return_shape")
                counts[api]["observed_returns"] += 1
                counts[api]["observed_successes"] += int(data["returned"]["ok"])
                del pending[call_id]
    except Exception as error:
        note = type(error).__name__+":"+str(error)[:512]
    return dict(scope="observed complete raw prefix records; not an adoption grant",
                counts=counts, unmatched_requests=tuple(sorted(pending.items())),
                unobserved_or_unmatched_actual_calls=None, incomplete_reason=note)
