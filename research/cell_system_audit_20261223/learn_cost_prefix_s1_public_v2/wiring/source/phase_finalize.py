"""Terminal settlement: every original reservation remains fail-closed on error.

finish() is the production path and obtains the real observation itself.
_finish_observed() is the same settlement core used by the explicitly artificial
boundary qualification. Supplied observations neither authenticate a runtime nor
authorize Reader/native calls. The before snapshot must already have admitted
the exact idle controller/supervisor set under runtime_measure's contract.
"""
import pathlib
import traceback

from bindings import require, pin, pinned, decode, put_json
from phase import WorkFailure, interval
import runtime_measure as measure
import cost_projection
import bindings as retained_io
from incremental_cost_store import persist_projection


def _reservation(original, record):
    require(original["schema"] == "hepta.learn.har.a4-phase-begin.v2"
            and record["unit"] == original["unit"]
            and record["phase_id"] == original["phase_id"]
            and record["learning_generation"] == original["learning_generation"]
            and record["stage"] == original["stage"],
            "same original phase identity, generation and stage")
    for name, field in (("reader_calls", "reader_reserved"), ("native_calls", "native_reserved")):
        cap = original[field]
        require(type(cap) is int and 0 <= cap < (1 << 63)
                and record["counts"][name]["reserved"] == cap,
                "same original prepaid reservation")
    return record


def check_original_phases(root, records, identity):
    """An omitted cost row cannot erase an original admission, including cold use."""
    root = pathlib.Path(root)
    selected = [r for r in records if r["unit"] == identity]
    indexed = {r["phase_id"]: r for r in selected}
    require(len(indexed) == len(selected), "unique original unit phase identities")
    seen = set()
    for directory in root.glob("phase.*"):
        require(directory.is_dir() and not directory.is_symlink(), "original phase directory")
        original = decode(pinned(pin(directory / "PHASE_BEGIN.json", 65536), 65536))
        cost = decode(pinned(pin(directory / "COST_PROJECTION.json", 8 * 1048576), 8 * 1048576))
        record = _reservation(original, cost["cost_record"])
        phase_id = original["phase_id"]
        require(original["unit"] == identity and directory.name == "phase." + phase_id
                and phase_id not in seen and phase_id in indexed
                and record == indexed[phase_id],
                "every prior original admission has its same retained cost record")
        seen.add(phase_id)
    require(seen == set(indexed), "each supplied unit cost has its original local admission")


def _original_phase(session, phase):
    require(phase.root == session.root / ("phase." + phase.phase_id)
            and phase.intent["path"] == str(phase.root / "PHASE_BEGIN.json"),
            "exact original phase directory and intent")
    original = decode(pinned(phase.intent, 65536))
    require(original["schema"] == "hepta.learn.har.a4-phase-begin.v2"
            and original["unit"] == session.identity
            and original["phase_id"] == phase.phase_id
            and original["learning_generation"] == phase.generation
            and original["stage"] == phase.stage
            and original["actual_before"] == phase.before
            and original["original_resume_deadline_ns"] == phase.deadline_ns == session.deadline_ns
            and original["automatic_retries"] == 0,
            "unaltered original phase admission")
    _reservation(original, {
        "unit": session.identity, "phase_id": phase.phase_id,
        "learning_generation": phase.generation, "stage": phase.stage, "counts": phase.counts,
    })
    return original


def _original_input(session, phase, original, input_pin):
    invocation = decode(pinned(input_pin, 1048576))
    clock = invocation["clock"]
    before = phase.before["clock"]
    require(invocation["unit_id"] == session.identity
            and invocation["invocation_id"] == phase.phase_id
            and invocation["learning_generation"] == phase.generation
            and invocation["phase"] == phase.stage
            and len(invocation["windows"]) == original["reader_reserved"]
            and original["native_reserved"] == 0,
            "A2 input belongs to this original reservation")
    require(clock["boot_id"] == before["boot_id"]
            and clock["time_namespace"] == before["time_namespace"]
            and before["monotonic_ns"] <= clock["caller_monotonic_ns"]
            and clock["deadline_monotonic_ns"] == phase.deadline_ns,
            "same original phase clock and unrefreshed deadline")
    return invocation


def normalized(phase, after, status, receipt_sha256):
    measured = measure.difference(phase.before, after)
    return {
        "phase_id": phase.phase_id, "unit": phase.session.identity, "category": "unit_science",
        "learning_generation": phase.generation, "stage": phase.stage,
        "clock_id": phase.before["clock_id"],
        "started_ns": phase.before["clock"]["monotonic_ns"],
        "finished_ns": None if status == "UNKNOWN" else after["clock"]["monotonic_ns"],
        "observed_through_ns": after["clock"]["monotonic_ns"], "status": status, **measured,
        "counts": phase.counts, "receipt_sha256": receipt_sha256,
    }


def finish(session, phase, status, error=None, input_pin=None, verified=None):
    # Observation failure also leaves PHASE_BEGIN and the in-flight marker.
    session.stopped = True
    after = measure.snapshot(session.root, exclusive=False)
    return _finish_observed(session, phase, status, after, error, input_pin, verified)


def _finish_observed(session, phase, status, after, error=None, input_pin=None, verified=None):
    """Settle an already observed original phase; never acquire or dispatch work."""
    session.stopped = True
    original = _original_phase(session, phase)
    require(status in ("COMPLETE", "FAILED", "UNKNOWN"), "declared terminal projection status")
    require(phase.before["controller_pid"] in phase.before["pids"],
            "original admitted idle set contains its controller")
    # Equality to the admitted original idle set supports a separately bound
    # task supervisor without silently admitting any additional workload PID.
    members = after["pids"] == phase.before["pids"]
    if not members:
        status = "UNKNOWN"
    if (after["clock"]["monotonic_ns"] >= session.deadline_ns
            or after["retained_unit_output_bytes"] > measure.LIMIT_OUTPUT):
        status = "FAILED" if members else "UNKNOWN"
    measured = measure.difference(phase.before, after)
    start, end = phase.before["clock"]["monotonic_ns"], after["clock"]["monotonic_ns"]
    detail = put_json(phase.root / "ORIGINAL_PHASE_RESULT.json", {
        "schema": "hepta.learn.har.a4-phase-result.v2", "unit": session.identity,
        "phase_id": phase.phase_id, "learning_generation": phase.generation, "stage": phase.stage,
        "status": status, "error": error, "original_before": phase.before, "actual_after": after,
        "counts": phase.counts, "original_receipts": phase.receipts,
        "original_resume_deadline_ns": session.deadline_ns, "actual_remaining_pids": after["pids"],
        "automatic_retries": 0, "physical_IO_bytes_not_claimed": True,
    }, 4 * 1048576)
    if input_pin is None:
        record = normalized(phase, after, status, detail["sha256"])
        projection = {"cost_record": record, "original_phase_pin": detail, "scientific_authority": False}
    else:
        try:
            invocation = _original_input(session, phase, original, input_pin)
            outer = put_json(phase.root / "OUTER_OBSERVATION.json", {
                "schema": "hepta.learn.har.a4-outer-observation.v2",
                "input_sha256": input_pin["sha256"], "invocation_id": invocation["invocation_id"],
                "unit": session.identity, "clock_id": phase.before["clock_id"], "clock_kind": "CLOCK_MONOTONIC",
                "boot_id": phase.before["clock"]["boot_id"],
                "time_namespace": phase.before["clock"]["time_namespace"],
                "started_ns": start, "finished_ns": None if status == "UNKNOWN" else end,
                "observed_through_ns": end, "status": status, **measured,
                "original_runtime_receipts": [phase.intent, detail, *phase.receipts[1:]],
            }, 4 * 1048576)
            projection = cost_projection.phase(input_pin, outer, session.references,
                                               verified if status == "COMPLETE" else None)
            _reservation(original, projection["cost_record"])
        except BaseException:
            failure = put_json(phase.root / "PROJECTION_FAILURE.json", {
                "schema": "hepta.learn.har.a4-projection-failure.v2", "unit": session.identity,
                "original_admission": phase.intent, "original_input": input_pin,
                "original_runtime_result": detail, "error": traceback.format_exc(),
                "status": "UNRESOLVED_NO_NEW_ADMISSION",
                "original_reservations": {"reader_reserved": original["reader_reserved"],
                                          "native_reserved": original["native_reserved"]},
                "counts_observed_before_projection_failure": phase.counts,
                "zero_cost_inference": False, "automatic_retries": 0,
            }, 4 * 1048576)
            # Preserve the whole original reservation as UNKNOWN, not exact
            # zero. Raw prefix observations are retained above, but an invalid
            # outer projection is not promoted to a complete numerical result.
            cap = original["reader_reserved"]
            phase.counts["reader_calls"] = interval(cap, 0, cap, None)
            phase.counts["reader_completed_records"] = 0
            status = "UNKNOWN"
            record = normalized(phase, after, status, failure["sha256"])
            projection = {
                "cost_record": record, "original_phase_pin": detail,
                "projection_failure": failure, "original_input_pin": input_pin,
                "scalar_counts_are_lower_bounds_if_not_complete": True,
                "scientific_authority": False,
            }
    _reservation(original, projection["cost_record"])
    session.references["ledger_schema"].validate_phase(projection["cost_record"])
    ticket = session.records.prepare_append(projection["cost_record"],
                                            cost_path=phase.root / "COST_PROJECTION.json")
    retained = persist_projection(retained_io, phase.root / "COST_PROJECTION.json", projection)
    # Missing/partial COST blocks cold entry. A complete COST omitted from the
    # supplied record list also blocks cold entry; there is no zero-ledger reset.
    session.records.commit_after_cost_retained(ticket, retained)
    session.last = after
    session.inflight = None
    session.stopped = projection["cost_record"]["status"] != "COMPLETE"
    if session.stopped:
        raise WorkFailure(projection, error or "original unit phase failed")
    return projection
