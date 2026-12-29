"""Read actual feedback prefixes and owned worker files without replaying models."""
from pathlib import Path

from . import gain
from ..io_bound import MAX_CONTROL, publish_json, read_bounded, write_new
from ..readback import APIS, failed_prefix, inspect
from ..records import decoded, digest, encoded, require
from ..verify_binding import verify_calls, verify_initial


def readout_prefixes(port, token, directory):
    directory.mkdir(mode=0o700)
    status = port.status()
    attempts = tuple(decoded(raw) for raw in status["attempts"])
    require(len(attempts) <= 128 and len(status["consumed_labels"]) <= 128,
            "live_feedback_readout_bound")
    by_execution = {}
    for index, (raw, attempt) in enumerate(zip(status["attempts"], attempts, strict=True)):
        execution = attempt["execution_id"]
        require(execution not in by_execution, "live_feedback_duplicate_attempt")
        by_execution[execution] = attempt
        write_new(directory/("attempt-"+str(index).zfill(3)+".json"), raw+b"\n", MAX_CONTROL)
    origins = dict(port._origins)
    totals = {api:dict(requests=0, returns=0, successes=0) for api in APIS}
    rows, uncertain, pids, unknown_children = [], [], [], []
    closed_form_checks = completed = 0
    for index, label in enumerate(status["consumed_labels"]):
        folder = port._root/label
        execution = port.identity[:16]+"."+label
        attempt = by_execution.get(execution)
        row = dict(index=index, label=label, execution_id=execution, directory=str(folder))
        child = None if attempt is None else attempt.get("child")
        if child is None and (folder/"CHILD_FINISH.json").is_file():
            child = decoded(read_bounded(folder/"CHILD_FINISH.json", MAX_CONTROL))
        if child is not None:
            require(child["schema"] == "hepta.memory-router.rust-child.v2"
                    and child["execution_id"] == execution, "live_feedback_original_child_identity")
            if type(child.get("pid")) is int:
                pids.append(child["pid"])
            row["child"] = child
        if (child is None or type(child.get("pid")) is not int) and (attempt is None
                or attempt.get("dispatch_entered") is not False):
            unknown_children.append(execution)
        if (folder/"rust/RESULT.json").is_file():
            request = read_bounded(folder/"REQUEST.json", 65536)
            rb = inspect(folder/"rust", request, execution)
            source = next((value for value in origins.values()
                           if value.execution_id == execution), None)
            # Complete actual journals remain counted even if later ownership failed.
            for api in APIS:
                for field in totals[api]:
                    totals[api][field] += rb.result["counters"][api][field]
            row.update(counters=rb.result["counters"],
                result_sha256=digest(rb.result_bytes), journal_sha256=digest(rb.journal_bytes),
                actual_journal_records=len(rb.journal_bytes.splitlines()),
                unknown_public_api_tail=False, owned_origin=None if source is None else source.identity)
            completed += 1
            if source is not None:
                require(port.owns_origin(token, source), "live_feedback_private_actual_origin")
                verify_calls(rb, {"initial":source.endpoint})
                observed = verify_initial(rb, source.endpoint, execution, "atomic_batch")
                require(observed.logits == source.raw_logits_q24
                        and observed.drive == source.drive_q24
                        and observed.rust_identity == source.rust_identity
                        and observed.body == source.rust_body_json,
                        "live_feedback_original_readout_body")
                query = source.endpoint.query
                require(len(query) == 16, "live_feedback_actual_query_width")
                words = tuple(int.from_bytes(query[k:k+2], "little", signed=True)
                              for k in range(0, 16, 2))
                require(all(-gain.S <= word <= gain.S for word in words),
                        "live_feedback_actual_query_domain")
                closed_form_checks += 1
                expected = (words[1]*gain.S, -words[1]*gain.S,
                            words[1]*(gain.S//2), -words[1]*(gain.S//2))
                require(source.raw_logits_q24 == expected
                        and source.drive_q24 == tuple(max(-gain.Q, min(gain.Q, x)) for x in expected),
                        "live_feedback_actual_U_identity_after_Rust_return")
                row.update(actual_query_words=words, actual_raw_logits=source.raw_logits_q24,
                    actual_drive=source.drive_q24, fixture_postreturn_check=True,
                    expected_values_used_for_owner=False)
            if (child is None or child.get("confirmed_quiescent") is not True
                    or child.get("authority_completion_recorded") is not True
                    or child.get("returncode") != 0 or child.get("reason") is not None
                    or child.get("wait4_rusage") is None
                    or child["wait4_rusage"].get("pid") != child.get("pid")):
                uncertain.append(dict(execution=execution, scope="owned_child_completion_or_cost"))
        elif attempt is not None and attempt.get("dispatch_entered") is False:
            row.update(actual_public_api_calls=0, dispatch_not_entered=True)
        else:
            try:
                row["actual_prefix"] = failed_prefix(folder/"rust", execution)
            except BaseException as error:
                row["prefix_error"] = dict(type=type(error).__name__, error=str(error)[:2048])
            row["unknown_public_api_tail"] = True
            uncertain.append(dict(execution=execution, scope="incomplete_original_prefix",
                                  actual_remaining_calls=None))
        if attempt is None:
            uncertain.append(dict(execution=execution, scope="consumed_label_without_attempt_record"))
        publish_json(directory/(str(index).zfill(3)+".json"), row)
        rows.append(dict(label=label, execution_id=execution,
            pid=None if child is None else child.get("pid"),
            row_file=str(directory/(str(index).zfill(3)+".json")),
            original_result_sha256=row.get("result_sha256"),
            original_journal_sha256=row.get("journal_sha256"),
            owned_origin=row.get("owned_origin"), known_complete_result="counters" in row))
    result = dict(consumed_labels=len(status["consumed_labels"]), attempt_records=len(attempts),
        privately_issued_origins=len(origins), complete_original_results=completed,
        known_rust_children=len(pids), known_pids=pids, unique_pid_values=len(set(pids)),
        owned_execution_ids=tuple(row["execution_id"] for row in rows),
        unknown_child_executions=unknown_children,
        actual_rust_children=len(pids) if not unknown_children else None,
        counters_from_complete_journals=totals, uncertain=uncertain,
        actual_unobserved_calls=None if uncertain else 0,
        fixture_postreturn_checks=closed_form_checks, rows=rows,
        readback_model_or_cell_calls=0, no_origin_or_registry_reset=True)
    publish_json(directory/"SUMMARY.json", result)
    return result


def worker_prefixes(workers, directory):
    directory.mkdir(mode=0o700)
    rows, requests, returns = [], 0, 0
    for worker in workers:
        require(worker.quiescent() is True, "live_feedback_worker_not_quiescent_at_readback")
        status = worker.status()
        attempts = tuple(decoded(raw) for raw in status["attempts"])
        require(len(attempts) <= 512, "live_feedback_worker_prefix_bound")
        for attempt in attempts:
            folder = Path(attempt["directory"])
            require(folder.parent == worker._root, "live_feedback_original_worker_directory")
            request = decoded(read_bounded(folder/"REQUEST.json", 65536))
            require(request["worker"] == worker.identity
                    and request["ordinal"] == attempt["ordinal"]
                    and request["request_identity"] == attempt["request"],
                    "live_feedback_actual_worker_request")
            if attempt.get("pair_returned") is True:
                raw = read_bounded(folder/"RETURN.json", 65536)
                returned = decoded(raw)
                require(returned["worker"] == worker.identity
                        and returned["request_identity"] == attempt["request"]
                        and returned["result"] == attempt["result"]
                        and returned["actual_pair_requests"] == returned["actual_pair_returns"] == 1,
                        "live_feedback_actual_worker_return")
            requests += int(attempt.get("pair_requested") is True)
            returns += int(attempt.get("pair_returned") is True)
        require(sum(item.get("pair_requested") is True for item in attempts)
                == status["actual_pair_requests"]
                and sum(item.get("pair_returned") is True for item in attempts)
                == status["actual_pair_returns"], "live_feedback_worker_raw_count")
        value = dict(status, attempts=attempts)
        publish_json(directory/("worker-"+str(status["slot"])+".json"), value)
        rows.append(dict(identity=worker.identity, slot=status["slot"],
            actual_pair_requests=status["actual_pair_requests"],
            actual_pair_returns=status["actual_pair_returns"], failed=status["failed"]))
    return dict(actual_host_pair_requests=requests, actual_host_pair_returns=returns,
                workers=rows, new_hia_calls=0, new_readback_pair_evaluations=0)
