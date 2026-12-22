"""Pure contract and candidate-Core checks; never run Hepta or SQLite."""
from __future__ import annotations

from dataclasses import replace
import importlib.util
import json
from pathlib import Path
import struct
import unittest

from sqlite_resource_state_reference import (
    Event as E, State, U64_MAX, INVALID, SHORT, REPLY_BYTES,
    canonical, decode_reply, oracle, request, step, trace,
)
from sqlite_resource_state_cases import OPEN, ACTIVE, PREPARED, STEPPING, TRACES, vectors
from sqlite_resource_state_core_support import PureCore, inspect_core

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "examples/hia_program/sqlite_resource_state.core.hepta"

class ResourceContractTests(unittest.TestCase):
    def assert_rejected(self, state, event, code=8, overrides=None):
        raw, reply = oracle(request(state, event, overrides))
        self.assertEqual(raw, REPLY_BYTES)
        actual, following = decode_reply(reply)
        self.assertEqual(actual, code)
        self.assertEqual(following, state)

    def test_complete_success_lifecycle_and_generation_reuse(self):
        states = trace(TRACES["commit_close_reopen"])
        self.assertEqual(states[1].connection, 1)
        self.assertEqual(states[1].pending, 1)
        self.assertEqual(states[2].connection, 2)
        self.assertEqual(states[2].pending, 0)
        self.assertEqual(states[-1].connection_generation, 2)
        self.assertEqual(states[-1].last_result, 1)
        self.assertEqual(states[-1].transaction, 0)
        self.assertEqual(states[-1].statement, 0)

    def test_parent_and_identity_guards_precede_transition(self):
        state = trace(PREPARED)[-1]
        self.assertEqual(state.transaction_parent, state.connection_generation)
        self.assertEqual(state.statement_connection, state.connection_generation)
        self.assertEqual(state.statement_transaction, state.transaction_generation)
        self.assert_rejected(state, E.COMMIT_REQUEST)
        self.assert_rejected(state, E.CLOSE_REQUEST)
        self.assert_rejected(state, E.OPENED, 1, {1: 999, 2: 998})
        self.assert_rejected(state, E.OPENED, 2, {2: 999})
        self.assert_rejected(state, E.FINALIZE_REQUEST, 4, {4: state.connection_generation - 1})
        self.assert_rejected(state, E.FINALIZE_REQUEST, 5, {5: state.transaction_generation - 1})
        self.assert_rejected(state, E.FINALIZE_REQUEST, 6, {6: state.statement_generation - 1})

    def test_reused_statement_generation_rejects_previous_handle(self):
        first = trace(PREPARED)[-1]
        second = trace(PREPARED + [E.FINALIZE_REQUEST, E.FINALIZED,
                                  E.PREPARE_REQUEST, E.PREPARED])[-1]
        self.assertEqual(second.statement_generation, first.statement_generation + 1)
        self.assert_rejected(second, E.STEP_REQUEST, 6, {6: first.statement_generation})

    def test_late_ack_has_a_distinct_pending_call_ticket(self):
        first = trace(STEPPING)[-1]
        second = trace(STEPPING + [E.ROW, E.STEP_REQUEST])[-1]
        self.assertEqual(first.statement_generation, second.statement_generation)
        self.assertGreater(second.pending, first.pending)
        self.assert_rejected(second, E.ROW, 7, {7: first.pending})

    def test_cancel_keeps_inflight_call_then_requires_child_cleanup(self):
        running = trace(STEPPING)[-1]
        code, cancelled = step(running, E.CANCEL_REQUEST)
        self.assertEqual(code, 0)
        self.assertEqual(cancelled.pending, running.pending)
        self.assertEqual(cancelled.statement, 3)
        self.assert_rejected(cancelled, E.FINALIZE_REQUEST)
        self.assert_rejected(cancelled, E.ROLLBACK_REQUEST)
        _, row = step(cancelled, E.ROW)
        self.assert_rejected(row, E.STEP_REQUEST)
        self.assert_rejected(row, E.COMMIT_REQUEST)
        final = trace([E.FINALIZE_REQUEST, E.FINALIZED,
                       E.ROLLBACK_REQUEST, E.ROLLED_BACK], initial=row)[-1]
        self.assertEqual(final.last_result, 2)

    def test_cancel_during_begin_waits_for_begin_fact(self):
        pending = trace(OPEN + [E.BEGIN_REQUEST, E.CANCEL_REQUEST])[-1]
        self.assert_rejected(pending, E.ROLLBACK_REQUEST)
        _, begun = step(pending, E.BEGAN)
        self.assertEqual(begun.cancelled, 1)
        self.assert_rejected(begun, E.PREPARE_REQUEST)
        self.assert_rejected(begun, E.COMMIT_REQUEST)
        self.assertEqual(trace([E.ROLLBACK_REQUEST, E.ROLLED_BACK], initial=begun)[-1].last_result, 2)

    def test_cancel_cannot_relabel_a_real_commit(self):
        committed = trace(TRACES["cancel_commit_success"])[-1]
        self.assertEqual(committed.last_result, 1)
        self.assertEqual(committed.transaction, 0)
        self.assertEqual(committed.cancelled, 0)
        self.assert_rejected(committed, E.ROLLED_BACK)
        rejected = trace(TRACES["cancel_commit_rejected"])[-1]
        self.assertEqual(rejected.last_result, 2)

    def test_unknown_is_not_rollback_and_blocks_reuse_until_external_resolution(self):
        unknown = trace(ACTIVE + [E.COMMIT_REQUEST, E.CALL_UNKNOWN])[-1]
        self.assertEqual((unknown.connection, unknown.transaction, unknown.last_result), (4, 5, 0))
        for event in (E.OPEN_REQUEST, E.COMMIT_REQUEST, E.ROLLBACK_REQUEST,
                      E.RESOLVE_COMMITTED, E.RESOLVE_NOT_COMMITTED, E.CLOSE_REQUEST):
            self.assert_rejected(unknown, event)
        _, disposed = step(unknown, E.QUARANTINE_DISPOSED)
        self.assertEqual((disposed.connection, disposed.transaction), (0, 5))
        self.assert_rejected(disposed, E.OPEN_REQUEST)
        _, resolved = step(disposed, E.RESOLVE_NOT_COMMITTED)
        self.assertEqual((resolved.transaction, resolved.last_result), (0, 3))
        self.assertEqual(step(resolved, E.OPEN_REQUEST)[0], 0)

    def test_unknown_statement_keeps_parent_relation_until_physical_disposal(self):
        old = trace(STEPPING)[-1]
        _, unknown = step(old, E.CALL_UNKNOWN)
        self.assertEqual(unknown.statement, 8)
        self.assertEqual(unknown.statement_connection, old.connection_generation)
        self.assertEqual(unknown.statement_transaction, old.transaction_generation)
        self.assert_rejected(unknown, E.FINALIZE_REQUEST)
        _, disposed = step(unknown, E.QUARANTINE_DISPOSED)
        self.assertEqual((disposed.statement, disposed.statement_connection, disposed.statement_transaction), (0, 0, 0))
        self.assertEqual(disposed.transaction, 5)

    def test_refusal_order_and_no_wrap(self):
        valid = request(State(), E.OPEN_REQUEST)
        self.assertEqual(oracle(valid[:-1], 0), (INVALID, None))
        self.assertEqual(oracle(request(State(), E.OPEN_REQUEST, {1: 999}), 0), (SHORT, None))
        s = replace(State(), revision=U64_MAX, connection_generation=U64_MAX)
        self.assertTrue(canonical(s))
        self.assert_rejected(s, E.OPEN_REQUEST, 9)
        active = replace(trace(ACTIVE)[-1], revision=U64_MAX)
        self.assert_rejected(active, E.CANCEL_REQUEST, 10)

    def test_every_event_has_a_positive_directed_trace(self):
        observed = {event for events in TRACES.values() for event in events}
        self.assertEqual(observed, set(E))
        for name, events in TRACES.items():
            with self.subTest(name=name):
                for state in trace(events):
                    self.assertTrue(canonical(state))


    def test_review_counterexample_open_cannot_consume_last_ack_revision(self):
        s = replace(State(), revision=U64_MAX - 1, connection_generation=1,
                    transaction_generation=1, last_result=2)
        self.assertTrue(canonical(s))
        self.assert_rejected(s, E.OPEN_REQUEST, 10)
        safe = replace(s, revision=U64_MAX - 5)
        final = trace([E.OPEN_REQUEST, E.OPENED, E.CLOSE_REQUEST,
                       E.CALL_UNKNOWN, E.QUARANTINE_DISPOSED], initial=safe)[-1]
        self.assertEqual(final.revision, U64_MAX)
        self.assertEqual((final.connection, final.transaction, final.statement), (0, 0, 0))

    def test_review_counterexample_unknown_reserves_physical_disposal(self):
        opening = trace([E.OPEN_REQUEST])[-1]
        too_late = replace(opening, revision=U64_MAX - 1)
        self.assert_rejected(too_late, E.CALL_UNKNOWN, 10)
        safe = replace(opening, revision=U64_MAX - 2)
        final = trace([E.CALL_UNKNOWN, E.QUARANTINE_DISPOSED], initial=safe)[-1]
        self.assertEqual(final.revision, U64_MAX)
        self.assertEqual(final.connection, 0)

    def test_review_counterexample_repeated_cancel_preserves_commit_ack_cleanup(self):
        active = replace(trace(ACTIVE)[-1], revision=U64_MAX - 9)
        in_flight = trace([E.COMMIT_REQUEST, E.CANCEL_REQUEST, E.CANCEL_REQUEST], initial=active)[-1]
        self.assertEqual(in_flight.revision, U64_MAX - 6)
        self.assert_rejected(in_flight, E.CANCEL_REQUEST, 10)
        final = trace([E.COMMIT_FAILED_ACTIVE, E.ROLLBACK_REQUEST, E.ROLLED_BACK,
                       E.CLOSE_REQUEST, E.CALL_UNKNOWN, E.QUARANTINE_DISPOSED],
                      initial=in_flight)[-1]
        self.assertEqual(final.revision, U64_MAX)
        self.assertEqual(final.connection, 0)

    def test_review_counterexample_cancel_cannot_consume_rollback_ack(self):
        rolling = replace(trace(ACTIVE + [E.ROLLBACK_REQUEST])[-1], revision=U64_MAX - 4)
        self.assert_rejected(rolling, E.CANCEL_REQUEST, 10)
        final = trace([E.ROLLED_BACK, E.CLOSE_REQUEST, E.CALL_UNKNOWN, E.QUARANTINE_DISPOSED],
                      initial=rolling)[-1]
        self.assertEqual(final.revision, U64_MAX)
        self.assertEqual((final.connection, final.last_result), (0, 2))

    def test_all_resource_phases_have_a_reserved_finite_cleanup_path(self):
        from sqlite_resource_state_cases import reachable_states
        from sqlite_resource_state_reference import cleanup_event, cleanup_headroom
        phases = {}
        for _, state in reachable_states():
            if state.connection_generation:
                phases.setdefault((state.connection, state.transaction, state.statement, state.cancelled), state)
        for phase, seed in phases.items():
            with self.subTest(phase=phase):
                budget = cleanup_headroom(seed)
                state = replace(seed, revision=U64_MAX - budget)
                self.assertTrue(canonical(state))
                while budget:
                    event = cleanup_event(state)
                    self.assertIsNotNone(event)
                    code, following = step(state, event)
                    self.assertEqual(code, 0)
                    self.assertEqual(cleanup_headroom(following), budget - 1)
                    state, budget = following, budget - 1
                self.assertEqual(state.revision, U64_MAX)
                self.assertEqual((state.connection, state.transaction, state.statement), (0, 0, 0))

    def test_every_pending_ack_fits_the_reserved_budget(self):
        from sqlite_resource_state_cases import reachable_states
        from sqlite_resource_state_reference import allowed, advance, cleanup_headroom
        acks = (E.OPENED, E.OPEN_FAILED, E.BEGAN, E.BEGIN_FAILED, E.PREPARED, E.PREPARE_FAILED,
                E.ROW, E.DONE, E.STEP_FAILED, E.FINALIZED, E.COMMITTED,
                E.COMMIT_FAILED_ACTIVE, E.COMMIT_FAILED_ROLLED_BACK, E.ROLLED_BACK,
                E.CLOSED, E.CALL_UNKNOWN)
        for _, state in reachable_states():
            if not state.pending:
                continue
            for event in acks:
                if allowed(state, event):
                    with self.subTest(state=state, event=event):
                        following = advance(state, event)
                        self.assertGreaterEqual(cleanup_headroom(state), 1 + cleanup_headroom(following))

class CandidateCoreTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.document = json.loads(SOURCE.read_bytes())
        cls.kernel = PureCore(cls.document)

    def test_generator_is_reproducible_and_only_existing_subset_is_used(self):
        path = ROOT / "tools/generate_hia_sqlite_resource_state.py"
        spec = importlib.util.spec_from_file_location("resource_state_authoring", path)
        authoring = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(authoring)
        self.assertEqual(authoring.source_bytes(), SOURCE.read_bytes())
        inspection = inspect_core(self.document)
        self.assertEqual(inspection["functions"], 8)
        self.assertNotIn("syscall", inspection["opcode_counts"])
        self.assertNotIn("owner.drop", inspection["opcode_counts"])

    def test_candidate_core_matches_independent_contract(self):
        cases = vectors()
        for name, data, capacity in cases:
            with self.subTest(name=name):
                expected_return, expected_reply = oracle(data, capacity)
                actual_return, output, work = self.kernel.invoke(data, capacity)
                self.assertEqual(actual_return, expected_return)
                if expected_reply is None:
                    self.assertEqual(output, bytes([0xA5] * (capacity + 17)))
                else:
                    self.assertEqual(output[:160], expected_reply)
                    self.assertEqual(output[160:], bytes([0xA5] * (capacity + 17 - 160)))
                    old = State(*struct.unpack("<25Q", data)[:16])
                    code, new = decode_reply(expected_reply)
                    if code:
                        self.assertEqual(new, old)
                    else:
                        self.assertEqual((new.owner, new.database), (old.owner, old.database))
                        self.assertEqual(new.revision, old.revision + 1)
                        self.assertTrue(canonical(new))
                self.assertEqual(work, bytes([0x5A] * 31))

if __name__ == "__main__":
    unittest.main()

