"""Read actual written prefixes and materializations; never replay an operator."""
from pathlib import Path

from .epoch_control_journal import MAX_LINE, MAX_RECORDS
from .io_bound import MAX_BINARY, MAX_CONTROL, read_bounded
from .records import decoded, digest, encoded, identity, require


def stream(path, maximum):
    raw = read_bounded(path, MAX_BINARY)
    rows = []
    for line in raw.splitlines(keepends=True):
        require(len(rows) < maximum and len(line) <= MAX_LINE and line.endswith(b"\n"),
                "query_readback_stream_budget")
        value = decoded(line, MAX_LINE)
        require(value["sequence"] == len(rows) and encoded(value)+b"\n" == line,
                "query_readback_canonical_stream")
        rows.append(value)
    return tuple(rows), dict(path=str(path), bytes=len(raw), records=len(rows), sha256=digest(raw))


def actual_prefixes(directory, cost):
    directory = Path(directory)
    owner = cost["owner"]
    require(owner is not None and not cost["cleanup_errors"] and cost["event_prefix"] is not None,
            "query_complete_control_observation")
    controls, event_summary = stream(directory/"EVENTS.jsonl", MAX_RECORDS)
    require(cost["event_prefix"]["frozen_readback"] is True
            and event_summary == {key: cost["event_prefix"][key] for key in event_summary},
            "query_control_frozen_journal_readback")
    summaries, events = {}, {}
    for name, maximum in (("OWNER", 4096), ("MODEL", 4096), ("INPUT", 4096), ("RISK", 2048)):
        events[name], summaries[name] = stream(directory/(name+".jsonl"), maximum)
    require(all(item["owner"] == owner["owner"] for item in events["OWNER"]),
            "actual_owner_prefix_identity")
    contexts = {}
    for item in events["OWNER"]:
        if item["event"] == "context_ready":
            data = item["data"]
            require(data["context"] not in contexts and data["local_transition"] == 0,
                    "unique_real_context_entry")
            contexts[data["context"]] = data
    requests, responses, pair_count = {}, {}, 0
    for worker in cost["workers"]:
        require(worker["busy"] is False and worker["failed"] is False,
                "registered_host_workers_confirmed_finished")
        for ordinal, attempt in enumerate(worker["attempts"]):
            root = Path(attempt["directory"])
            require(root.is_absolute() and root.parent == directory/("worker-"+str(worker["slot"]))
                    and root.name == str(ordinal).zfill(4)
                    and attempt["ordinal"] == ordinal and attempt["status"] == "response_issued",
                    "actual_worker_attempt_identity")
            request_raw = read_bounded(root/"REQUEST.json", MAX_CONTROL)
            returned_raw = read_bounded(root/"RETURN.json", 65536)
            request, returned = decoded(request_raw), decoded(returned_raw)
            require(encoded(request)+b"\n" == request_raw and encoded(returned)+b"\n" == returned_raw,
                    "actual_worker_canonical_originals")
            req = request["request"]
            key = identity(dict(schema="hepta.memory-router.epoch-pair-request.v1", request=req))
            require(key == request["request_identity"] == returned["request_identity"] == attempt["request"]
                    and key not in requests and req["slot"] == worker["slot"]
                    and req["owner_label"] == worker["owner"] == owner["owner"]
                    and request["worker"] == returned["worker"] == worker["identity"]
                    and request["ordinal"] == returned["ordinal"] == ordinal,
                    "actual_worker_complete_request_binding")
            context = contexts[req["context_identity"]]
            require(req["map_identity"] == context["map"]
                    and req["origin_identity"] == context["origin"]
                    and req["global_open_sequence"] < len(events["OWNER"]),
                    "actual_worker_frozen_context_map")
            k, mod = req["local_transition"], min(req["local_transition"], 2)+1
            require(req["value_indices"] == [k-(k+r)%mod for r in range(8)]
                    and req["feature_indices"] == [k-(k+2*r+1)%mod for r in range(8)],
                    "actual_worker_registered_independent_read_schedule")
            execution = worker["identity"]+":"+str(ordinal)
            response = identity(dict(schema="hepta.memory-router.epoch-pair-response.v1",
                request=key, result=returned["result"], execution=execution,
                receipt=digest(returned_raw)))
            require(returned["execution"] == execution and response == attempt["response"]
                    and returned["result"] == attempt["result"]
                    and returned["actual_pair_requests"] == returned["actual_pair_returns"] == 1
                    and returned["native_calls"] == returned["memory_predictions"] == 0,
                    "actual_worker_original_return_binding")
            requests[key] = req
            responses[response] = dict(request=key, result=returned["result"],
                                      receipt=digest(returned_raw), execution=execution)
            pair_count += 1
        require(worker["actual_pair_requests"] == worker["actual_pair_returns"]
                == worker["issued_responses"] == len(worker["attempts"]),
                "all_registered_worker_attempts_returned")
    all_contexts = list(owner["completed_contexts"])
    if owner["context"] is not None and owner["context"]["identity"] not in {
            row["context"]["identity"] for row in all_contexts}:
        all_contexts.append(dict(context=owner["context"], latest=owner["latest"]))
    checked_materializations = 0
    for row in all_contexts:
        context = row["context"]
        for cell, update in enumerate(row["latest"]):
            if update is None:
                continue
            response = responses[update["response"]["identity"]]
            require(update["request_identity"] == response["request"]
                    and encoded(update["request"]) == encoded(requests[response["request"]])
                    and list(update["result"]) == response["result"]
                    and list(context["state"][2*cell:2*cell+2]) == response["result"]
                    and update["response"]["original_receipt_sha256"] == response["receipt"]
                    and update["response"]["execution"] == response["execution"]
                    and update["context"] == context["identity"]
                    and update["map"] == context["fixed"]["identity"],
                    "latest_actual_materialization_original_prefix")
            checked_materializations += 1
    children = []
    accounting = cost["accounting"]
    require(accounting is not None and not accounting["uncertain"]
            and not accounting["unknown_child_attempts"], "rust_actual_prefixes_complete")
    for row in accounting["rows"]:
        raw = read_bounded(directory/"actual-builds"/("attempt-"+str(row["attempt"]).zfill(2)+".json"),
                           MAX_CONTROL)
        attempt = decoded(raw)
        child = attempt["child"]
        child_raw = read_bounded(Path(row["directory"])/"CHILD_FINISH.json", MAX_CONTROL)
        require(encoded(child) == encoded(decoded(child_raw))
                and child["confirmed_quiescent"] is True
                and child["authority_completion_recorded"] is True
                and child["returncode"] == 0 and child["reason"] is None
                and not child["errors"] and child["pid"] in accounting["known_rust_pids"]
                and child["wait4_rusage"]["pid"] == child["pid"],
                "original_exact_owned_pid_completion")
        children.append(dict(pid=child["pid"], child_finish_sha256=digest(child_raw),
                             wait4_rusage=child["wait4_rusage"]))
    require(len(children) == len(set(row["pid"] for row in children))
            == accounting["actual_rust_children"], "unique_actual_rust_children")
    ready = [item for item in events["OWNER"] if item["event"] == "transition_ready"]
    require(len(ready) == cost["counts"]["cell_state_publications"],
            "actual_whole_state_publication_count")
    return dict(streams=summaries, control_stream=event_summary, actual_host_pairs=pair_count,
        original_worker_requests=len(requests), original_worker_returns=len(responses),
        materializations_checked=checked_materializations, exact_owned_children=children,
        actual_context_publications=len(contexts), cell_publications=len(ready),
        memory_or_cell_recomputations=0)
