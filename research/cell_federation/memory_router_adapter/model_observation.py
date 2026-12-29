"""Bounded evidence views and actual-method accounting for the fixed controls."""
from dataclasses import asdict
from pathlib import Path

from .io_bound import MAX_CONTROL, publish_json, read_bounded, write_new
from .readback import APIS, failed_prefix, inspect
from .records import decoded, digest, require


def origin_view(origin):
    return dict(identity=origin.identity, endpoint=origin.endpoint.identity,
        drive_q24=origin.drive_q24, raw_logits_q24=origin.raw_logits_q24,
        rust_identity=origin.rust_identity, rust_body_sha256=digest(origin.rust_body_json),
        build=origin.build_identity, execution_id=origin.execution_id,
        readout_call_id=origin.readout_call_id, result_digest=origin.result_digest,
        journal_digest=origin.journal_digest, authority=asdict(origin.authority_key))


def version_view(version):
    if version is None:
        return None
    return dict(identity=version.identity, contract=version.contract,
        generation=version.generation, parent=version.parent,
        origin=origin_view(version.origin), parameters=asdict(version.parameters))


def owner_view(owner):
    snap = owner.snapshot()
    states, maps, origins, used = owner.histories()
    return dict(owner=snap.owner_label, transition=snap.transition,
        active=version_view(snap.active), staged=version_view(snap.staged),
        state=snap.state, poisoned=snap.poisoned, states=states,
        maps=tuple((k, version_view(v)) for k, v in maps),
        origins=tuple(origin_view(origin) for origin in origins), used_origins=used)


def transition_view(item):
    value = dict(item)
    value["logical"] = version_view(value["logical"])
    value["executed"] = version_view(value["executed"])
    value["blocks"] = tuple(asdict(block) for block in value["blocks"])
    value["authority"] = dict(value["authority"],
        keys=tuple(asdict(key) for key in value["authority"]["keys"]))
    return value


def retained_live_except_poison(before, after):
    old, new = dict(before), dict(after)
    require(old.pop("poisoned") is False and new.pop("poisoned") is True,
            "failure_must_only_add_poison")
    require(old == new, "failed_batch_changed_live_or_history")


def tally_builds(builder, directory):
    """Read originals once; copied truncation/tamper fixtures are never counted."""
    totals = {api: dict(requests=0, returns=0, successes=0) for api in APIS}
    initial_predictions = candidate_predictions = 0
    known_pids, uncertain, unknown_children, rows = [], [], [], []
    attempts = builder.attempts()
    require(len(attempts) <= 64, "attempt_observation_bound")
    for number, raw in enumerate(attempts):
        attempt = decoded(raw)
        write_new(directory/("attempt-"+str(number).zfill(2)+".json"), raw+b"\n")
        folder = Path(attempt["directory"])
        require(folder.parent == builder._root, "actual_attempt_directory")
        child = attempt.get("child")
        child_file = folder/"CHILD_FINISH.json"
        if child is None and child_file.is_file():
            observed = decoded(read_bounded(child_file, MAX_CONTROL))
            require(observed["schema"] == "hepta.memory-router.rust-child.v2"
                    and observed["execution_id"] == attempt["execution_id"],
                    "original_child_finish_identity")
            child = observed
        if child is not None and type(child.get("pid")) is int:
            known_pids.append(child["pid"])
        elif attempt.get("dispatch_started"):
            unknown_children.append(number)
            uncertain.append(dict(attempt=number, actual_child_count=None))
        row = dict(attempt=number, directory=str(folder), execution_id=attempt["execution_id"],
                   locally_issued=attempt["status"] == "locally_issued" if "status" in attempt else False)
        if (folder/"rust/RESULT.json").is_file():
            request = read_bounded(folder/"REQUEST.json", 65536)
            rb = inspect(folder/"rust", request, attempt["execution_id"])
            for api in APIS:
                for field in totals[api]:
                    totals[api][field] += rb.result["counters"][api][field]
            predictions = rb.result["counters"]["raw_predict_q12"]["successes"]
            if decoded(request)["payload"]["operation"] == "initial":
                initial_predictions += predictions
            else:
                candidate_predictions += predictions
            row.update(counters=rb.result["counters"], result_sha256=digest(rb.result_bytes),
                journal_sha256=digest(rb.journal_bytes), outcome=rb.result["outcome"],
                unknown_actual_calls=0)
        elif attempt.get("dispatch_started"):
            observation = failed_prefix(folder/"rust", attempt["execution_id"])
            uncertain.append(dict(attempt=number, calls=observation))
            row.update(failed_prefix=observation, unknown_actual_calls=None)
        else:
            row.update(no_dispatch_entered=True, unknown_actual_calls=0)
        rows.append(row)
    require(len({row["execution_id"] for row in rows}) == len(rows), "reused_execution_identity")
    result = dict(attempt_count=len(attempts), known_rust_pids=known_pids,
        actual_rust_children=len(known_pids) if not unknown_children else None,
        known_rust_children=len(known_pids), unknown_child_attempts=unknown_children,
        counters_from_complete_original_journals=totals,
        initial_predictions=initial_predictions, candidate_predictions=candidate_predictions,
        uncertain=uncertain, rows=rows, active_reevaluations=0,
        copied_fixture_evaluations=0, ordinary_execute_receipts=0)
    publish_json(directory/"ACTUAL_BUILD_ACCOUNTING.json", result)
    return result
