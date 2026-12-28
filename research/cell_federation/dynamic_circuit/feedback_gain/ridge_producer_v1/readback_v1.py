"""Strict V1 ridge journal parser; the existing three-operation parser is untouched."""
from dataclasses import dataclass

from research.cell_federation.memory_router_adapter.io_bound import MAX_CONTROL, read_bounded
from .codec_v1 import decimal, decoded, digest, equal, fields, integer, require

APIS = ("artifact_from_bytes", "port_from_bytes", "raw_predict_q12",
        "ridge_new", "ridge_observe", "ridge_propose")
CHAIN = ("artifact_from_bytes", "port_from_bytes", "raw_predict_q12",
         "ridge_new", "ridge_observe", "ridge_propose", "artifact_from_bytes")
EVENTS = ("begin", "attachment", "api_request", "api_return", "prediction_retained",
          "synthetic_label_presented", "state_snapshot", "outcome")
ATTACHMENTS = {
    "source.artifact.bin": 58, "source.manifest.json": 32768, "source.selected.json": 16384,
    "PRELABEL.json": 65536, "candidate.artifact.bin": 58,
    "candidate.manifest.json": 32768, "candidate.selected.json": 16384}


@dataclass(frozen=True)
class Readback:
    result: dict
    result_bytes: bytes
    journal_bytes: bytes
    events: tuple
    calls: tuple
    attachments: dict


def inspect(directory, expected_request, execution_id):
    result_raw = read_bounded(directory/"RESULT.json", MAX_CONTROL)
    result = decoded(result_raw)
    fields(result, ("schema", "execution_id", "outcome", "counters", "journal",
        "counts_scope", "ordinary_execute_runtime_receipt", "authority_granted_by_builder"),
        "ridge_result_fields")
    require(result["schema"] == "hepta.memory-ridge.producer.result.v1"
            and result["execution_id"] == execution_id
            and result["counts_scope"] == "explicit_public_computational_methods"
            and result["ordinary_execute_runtime_receipt"] is None
            and result["authority_granted_by_builder"] is False, "ridge_result_identity")
    require(read_bounded(directory/"REQUEST.raw", 65536) == expected_request,
            "ridge_original_request_changed")
    manifest = fields(result["journal"], ("path", "records", "bytes", "sha256"),
                      "ridge_journal_manifest_fields")
    require(manifest["path"] == "EVENTS.jsonl" and integer(manifest["records"], 2, 64)
            and integer(manifest["bytes"], 1, MAX_CONTROL), "ridge_journal_budget")
    journal = read_bounded(directory/"EVENTS.jsonl", manifest["bytes"])
    require(len(journal) == manifest["bytes"] and digest(journal) == manifest["sha256"],
            "ridge_journal_digest_length")
    lines = journal.splitlines(keepends=True)
    require(len(lines) == manifest["records"] and all(line.endswith(b"\n")
            and len(line) <= 65536 for line in lines), "ridge_journal_lines")
    records, calls, attachments = [], [], {}
    counts = {api: dict(requests=0, returns=0, successes=0) for api in APIS}
    pending, previous_time = None, -1
    for index, line in enumerate(lines):
        record = decoded(line, 65536)
        fields(record, ("schema", "execution_id", "sequence", "elapsed_ns", "event", "data"),
               "ridge_event_fields")
        elapsed = decimal(record["elapsed_ns"])
        require(record["schema"] == "hepta.memory-ridge.producer.event.v1"
                and record["execution_id"] == execution_id
                and type(record["sequence"]) is int and record["sequence"] == index
                and elapsed >= previous_time and record["event"] in EVENTS,
                "ridge_event_identity_order_time")
        previous_time = elapsed
        event, data = record["event"], record["data"]
        require(type(data) is dict, "ridge_event_object")
        require(event == "begin" if index == 0 else event != "begin", "ridge_unique_begin")
        require(event == "outcome" if index == len(lines)-1 else event != "outcome",
                "ridge_unique_last_outcome")
        if pending is not None:
            require(event == "api_return", "ridge_request_immediate_return")
        if event == "begin":
            equal(data, dict(request_bytes=len(expected_request), request_sha256=digest(expected_request),
                max_records=64, max_line_bytes=65536, max_journal_bytes=MAX_CONTROL),
                "ridge_begin_binding")
        elif event == "attachment":
            fields(data, ("path", "bytes", "sha256"), "ridge_attachment_fields")
            name = data["path"]
            require(type(name) is str and name in ATTACHMENTS and name not in attachments,
                    "ridge_attachment_name_duplicate")
            require(integer(data["bytes"], 1, ATTACHMENTS[name]), "ridge_attachment_size")
            raw = read_bounded(directory/name, data["bytes"])
            require(len(raw) == data["bytes"] and digest(raw) == data["sha256"],
                    "ridge_attachment_binding")
            attachments[name] = (data, raw)
        elif event == "api_request":
            fields(data, ("call_id", "api", "input"), "ridge_request_fields")
            require(len(calls) < len(CHAIN) and data["api"] == CHAIN[len(calls)]
                    and type(data["call_id"]) is int and data["call_id"] == len(calls)
                    and type(data["input"]) is dict, "ridge_api_chain")
            counts[data["api"]]["requests"] += 1
            pending = (data, elapsed)
        elif event == "api_return":
            fields(data, ("call_id", "api", "call_wall_ns", "returned"), "ridge_return_fields")
            require(pending is not None, "ridge_return_without_request")
            issued, began = pending
            require(type(data["call_id"]) is int and data["call_id"] == issued["call_id"]
                    and data["api"] == issued["api"]
                    and decimal(data["call_wall_ns"]) <= elapsed-began, "ridge_return_binding_time")
            returned = data["returned"]
            require(type(returned) is dict and type(returned.get("ok")) is bool,
                    "ridge_return_shape")
            fields(returned, ("ok", "output") if returned["ok"] else ("ok", "error"),
                   "ridge_return_value_fields")
            require(type(returned["output"] if returned["ok"] else returned["error"])
                    is (dict if returned["ok"] else str), "ridge_return_type")
            counts[data["api"]]["returns"] += 1
            counts[data["api"]]["successes"] += int(returned["ok"])
            calls.append(dict(request=issued, response=data))
            pending = None
        elif event == "outcome":
            fields(data, ("outcome", "counters"), "ridge_outcome_fields")
            equal(data, dict(outcome=result["outcome"], counters=result["counters"]),
                  "ridge_outcome_result")
        records.append(record)
    require(pending is None, "ridge_unmatched_request_completion_unknown")
    require(all(call["response"]["returned"]["ok"] for call in calls[:-1]),
            "ridge_call_after_failed_return")
    fields(result["counters"], APIS, "ridge_counter_api_fields")
    for api, actual in counts.items():
        counter = fields(result["counters"][api], ("requests", "returns", "successes"),
                         "ridge_counter_fields")
        require(all(integer(x, 0, 7) for x in counter.values()), "ridge_counter_range")
        equal(counter, actual, "ridge_counter_actual")
    outcome = result["outcome"]
    require(type(outcome) is dict and outcome.get("owner_adoption_authorized") is False
            and outcome.get("source_use_authority_granted") is False, "ridge_no_authority_grant")
    status = outcome.get("status")
    require(status in ("candidate_ready", "no_update", "refused", "fatal"), "ridge_outcome_status")
    if status != "fatal":
        require(len(calls) == (7 if status == "candidate_ready" else 6)
                and calls[-1]["response"]["returned"]["ok"] is (status != "refused"),
                "ridge_completed_status_chain")
        expected = set(ATTACHMENTS) if status == "candidate_ready" else {
            name for name in ATTACHMENTS if not name.startswith("candidate.")}
        require(set(attachments) == expected, "ridge_completed_attachments")
    require({entry.name for entry in directory.iterdir()} ==
            {"REQUEST.raw", "EVENTS.jsonl", "RESULT.json"} | set(attachments),
            "ridge_actual_output_members")
    return Readback(result, result_raw, journal, tuple(records), tuple(calls), attachments)


def failed_prefix(directory, execution_id):
    """Read-only observations; missing or unmatched calls remain unknown."""
    counts = {api: dict(observed_requests=0, observed_returns=0, observed_successes=0)
              for api in APIS}
    pending, note = {}, None
    try:
        raw = read_bounded(directory/"EVENTS.jsonl", MAX_CONTROL)
        lines = raw.splitlines(keepends=True)
        require(len(lines) <= 64, "ridge_prefix_budget")
        for index, line in enumerate(lines):
            require(line.endswith(b"\n") and len(line) <= 65536, "ridge_prefix_incomplete_line")
            record = decoded(line, 65536)
            require(record.get("schema") == "hepta.memory-ridge.producer.event.v1"
                    and record.get("execution_id") == execution_id
                    and type(record.get("sequence")) is int and record["sequence"] == index,
                    "ridge_prefix_identity")
            data = record.get("data", {})
            api, call = data.get("api"), data.get("call_id")
            if record.get("event") == "api_request":
                require(api in APIS and integer(call, 0, 6) and call not in pending,
                        "ridge_prefix_request")
                counts[api]["observed_requests"] += 1
                pending[call] = api
            elif record.get("event") == "api_return":
                require(api in APIS and pending.get(call) == api
                        and type(data.get("returned", {}).get("ok")) is bool, "ridge_prefix_return")
                counts[api]["observed_returns"] += 1
                counts[api]["observed_successes"] += int(data["returned"]["ok"])
                del pending[call]
    except Exception as error:
        note = type(error).__name__+":"+str(error)[:512]
    return dict(scope="observed original complete prefix records; not a completion or authority grant",
        counts=counts, unmatched_requests=tuple(sorted(pending.items())),
        unobserved_or_unmatched_actual_calls=None, incomplete_reason=note)
