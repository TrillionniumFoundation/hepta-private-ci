"""Deterministic acceptance cases shared by source-model and real native tests."""
from __future__ import annotations

from dataclasses import replace
import random
import struct

from sqlite_resource_state_reference import (
    Event as E, State, U64_MAX, canonical, oracle, request, trace,
)

OPEN = [E.OPEN_REQUEST, E.OPENED]
ACTIVE = OPEN + [E.BEGIN_REQUEST, E.BEGAN]
PREPARED = ACTIVE + [E.PREPARE_REQUEST, E.PREPARED]
STEPPING = PREPARED + [E.STEP_REQUEST]
TRACES = {
    "commit_close_reopen": STEPPING + [E.ROW, E.STEP_REQUEST, E.DONE,
        E.FINALIZE_REQUEST, E.FINALIZED, E.COMMIT_REQUEST, E.COMMITTED,
        E.CLOSE_REQUEST, E.CLOSED, E.OPEN_REQUEST, E.OPENED],
    "begin_cancel": OPEN + [E.BEGIN_REQUEST, E.CANCEL_REQUEST, E.BEGAN,
        E.ROLLBACK_REQUEST, E.ROLLED_BACK],
    "cancel_row_cleanup": STEPPING + [E.CANCEL_REQUEST, E.ROW,
        E.FINALIZE_REQUEST, E.FINALIZED, E.ROLLBACK_REQUEST, E.ROLLED_BACK],
    "cancel_commit_success": ACTIVE + [E.COMMIT_REQUEST, E.CANCEL_REQUEST, E.COMMITTED],
    "cancel_commit_rejected": ACTIVE + [E.COMMIT_REQUEST, E.CANCEL_REQUEST,
        E.COMMIT_FAILED_ACTIVE, E.ROLLBACK_REQUEST, E.ROLLED_BACK],
    "commit_known_rollback": ACTIVE + [E.COMMIT_REQUEST, E.COMMIT_FAILED_ROLLED_BACK],
    "commit_unknown_committed": ACTIVE + [E.COMMIT_REQUEST, E.CALL_UNKNOWN,
        E.QUARANTINE_DISPOSED, E.RESOLVE_COMMITTED, E.OPEN_REQUEST, E.OPENED],
    "statement_unknown_not_committed": STEPPING + [E.CALL_UNKNOWN,
        E.QUARANTINE_DISPOSED, E.RESOLVE_NOT_COMMITTED],
    "open_failed_retry": [E.OPEN_REQUEST, E.OPEN_FAILED, E.OPEN_REQUEST, E.OPENED],
    "prepare_failed_retry": ACTIVE + [E.PREPARE_REQUEST, E.PREPARE_FAILED,
        E.PREPARE_REQUEST, E.PREPARED, E.FINALIZE_REQUEST, E.FINALIZED,
        E.ROLLBACK_REQUEST, E.ROLLED_BACK],
    "step_failed_cleanup": STEPPING + [E.STEP_FAILED, E.FINALIZE_REQUEST,
        E.FINALIZED, E.ROLLBACK_REQUEST, E.ROLLED_BACK],
    "close_unknown": OPEN + [E.CLOSE_REQUEST, E.CALL_UNKNOWN, E.QUARANTINE_DISPOSED,
        E.OPEN_REQUEST, E.OPENED],
    "begin_failed_after_cancel": OPEN + [E.BEGIN_REQUEST, E.CANCEL_REQUEST, E.BEGIN_FAILED],
    "begin_unknown": OPEN + [E.BEGIN_REQUEST, E.CALL_UNKNOWN,
        E.QUARANTINE_DISPOSED, E.RESOLVE_NOT_COMMITTED],
    "finalize_unknown": PREPARED + [E.FINALIZE_REQUEST, E.CALL_UNKNOWN,
        E.QUARANTINE_DISPOSED, E.RESOLVE_NOT_COMMITTED],
    "rollback_unknown": ACTIVE + [E.ROLLBACK_REQUEST, E.CALL_UNKNOWN,
        E.QUARANTINE_DISPOSED, E.RESOLVE_NOT_COMMITTED],
    "prepare_unknown": ACTIVE + [E.PREPARE_REQUEST, E.CALL_UNKNOWN,
        E.QUARANTINE_DISPOSED, E.RESOLVE_NOT_COMMITTED],
    "open_unknown": [E.OPEN_REQUEST, E.CALL_UNKNOWN, E.QUARANTINE_DISPOSED,
        E.OPEN_REQUEST, E.OPENED],
}

def reachable_states():
    result = {}
    for name, events in TRACES.items():
        for i, state in enumerate(trace(events)):
            result.setdefault(state.words(), (name + "_" + str(i), state))
    return list(result.values())

def vectors():
    """No expected bytes are extracted from the candidate or authoring source."""
    result = []
    states = reachable_states()
    for name, state in states:
        for event in E:
            result.append((name + "_" + event.name, request(state, event), 160))
    for name, state in states:
        for command_index in range(1, 8):
            values = [int(E.CALL_UNKNOWN), state.owner, state.database, state.revision,
                      state.connection_generation, state.transaction_generation,
                      state.statement_generation, state.pending, 0]
            stale = values[command_index] ^ 1
            result.append((name + "_identity_" + str(command_index),
                           request(state, E.CALL_UNKNOWN, {command_index: stale}), 176))
    seed = request(State(), E.OPEN_REQUEST)
    result.extend([
        ("short_input", seed[:-1], 160),
        ("long_input", seed + b"\0", 160),
        ("short_output", seed, 159),
        ("empty_output", seed, 0),
        ("invalid_before_short", seed[:-1], 0),
        ("semantic_after_short", request(State(), E.OPEN_REQUEST, {1: 999}), 159),
        ("reserved", request(State(), E.OPEN_REQUEST, {8: 1}), 160),
        ("event_zero", request(State(), 0), 160),
        ("event_high", request(State(), 29), 160),
    ])
    active = trace(ACTIVE)[-1]
    running = trace(STEPPING)[-1]
    prepared = trace(PREPARED)[-1]
    for label, changed in (
        ("wrong_tx_parent", replace(active, transaction_parent=2)),
        ("wrong_statement_connection", replace(prepared, statement_connection=2)),
        ("wrong_statement_transaction", replace(prepared, statement_transaction=2)),
        ("future_pending_ticket", replace(running, pending=running.revision + 1)),
        ("orphan_statement", replace(prepared, transaction=0, transaction_parent=0)),
        ("active_without_connection", replace(active, connection=0)),
        ("closed_cancelled", replace(State(), cancelled=1)),
        ("zero_owner", replace(State(), owner=0)),
        ("zero_database", replace(State(), database=0)),
        ("unknown_version", replace(State(), version=2)),
    ):
        assert not canonical(changed), label
        result.append((label, request(changed, E.OPEN_REQUEST), 160))
    overflow_cases = (
        ("connection_generation_exhausted", replace(State(), revision=U64_MAX,
            connection_generation=U64_MAX), E.OPEN_REQUEST),
        ("transaction_generation_exhausted", replace(trace(OPEN)[-1], revision=U64_MAX,
            transaction_generation=U64_MAX), E.BEGIN_REQUEST),
        ("statement_generation_exhausted", replace(active, revision=U64_MAX,
            statement_generation=U64_MAX), E.PREPARE_REQUEST),
        ("revision_exhausted", replace(active, revision=U64_MAX), E.CANCEL_REQUEST),
    )
    for label, state, event in overflow_cases:
        assert canonical(state), label
        result.append((label, request(state, event), 160))
    old_running = running
    second_running = trace(STEPPING + [E.ROW, E.STEP_REQUEST])[-1]
    result.append(("old_step_ack_ticket", request(second_running, E.ROW, {7: old_running.pending}), 160))
    result.append(("wrong_owner_before_other_errors",
                   request(second_running, E.OPENED, {1: 999, 2: 999, 7: 1}), 160))
    from sqlite_resource_state_reference import cleanup_headroom
    phases = {}
    for _, state in states:
        if state.connection_generation:
            phases.setdefault((state.connection, state.transaction, state.statement, state.cancelled), state)
    for phase, state in phases.items():
        cost = cleanup_headroom(state)
        for remaining in sorted({max(0, cost - 1), cost, cost + 1}):
            boundary = replace(state, revision=U64_MAX - remaining)
            assert canonical(boundary), phase
            for event in E:
                result.append(("headroom_" + str(phase) + "_" + str(remaining) + "_" + event.name,
                               request(boundary, event), 160))
    old_counterexample = replace(State(), revision=U64_MAX - 1, connection_generation=1,
                                 transaction_generation=1, last_result=2)
    result.append(("review_open_last_revision", request(old_counterexample, E.OPEN_REQUEST), 160))
    rng = random.Random(318457)
    for index in range(256):
        _, state = states[rng.randrange(len(states))]
        values = list(struct.unpack("<25Q", request(state, E(rng.randrange(1, 29)))))
        values[rng.randrange(25)] = rng.choice((0, 1, 2, 5, 8, 28, 29, U64_MAX))
        result.append(("mutated_" + str(index), struct.pack("<25Q", *values), rng.choice((0, 159, 160, 192))))
    return result

