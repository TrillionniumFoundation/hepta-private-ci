"""Independent integration review of replay, ancestry and owner transactions.

Every case executes the real numeric HCSN forward path. Fault injection uses
SQLite triggers or missing/corrupt event rows, never a mocked model. These
tests neither grant device authority nor claim learned semantic capabilities.
"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sqlite3
import tempfile
from threading import Barrier
import unittest

import numpy as np

from .owner import Owner
from .task import (authored_seed, candidate_from_knowledge,
                   candidate_with_exact_memory, evaluate, panel)


def observations(seed, count, receipts=None):
    rng = np.random.default_rng(seed)
    receipts = {} if receipts is None else receipts
    result = []
    for i in range(count):
        x = rng.uniform(-.15, .15, 32)
        x[0] = receipts.get(i, 0.)
        result.append((x, float(rng.uniform(.02, 1.9))))
    return result


def forward(model, events, state=None):
    values = []
    for x, elapsed in events:
        y, state, _ = model.step(x, state, elapsed=elapsed)
        values.append(y)
    return np.asarray(values), state


class MigrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = authored_seed()
        cls.cases = panel(580000, 9, [8, 32, 64], conflict=True)

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.path = Path(self.directory.name) / "migration.sqlite3"
        self.owner = Owner(self.path)
        self.owner.register("parent", "stem", self.base)
        self.owner.begin("parent", "root")

    def tearDown(self):
        self.owner.close()
        self.directory.cleanup()

    def gate(self, old, new):
        return evaluate(old, new, self.cases)[1]

    def advance(self, session, events, start=0):
        return [self.owner.step(session, start+i, x, elapsed=elapsed)
                for i, (x, elapsed) in enumerate(events)]

    def assert_state_equal(self, actual, expected):
        self.assertEqual(
            (actual.core_id, actual.cursor, actual.physical_time,
             actual.receipt, actual.receipt_cursor),
            (expected.core_id, expected.cursor, expected.physical_time,
             expected.receipt, expected.receipt_cursor))
        for field in ("boundary", "ready", "memory"):
            np.testing.assert_array_equal(getattr(actual, field), getattr(expected, field))

    def assert_trace_equal(self, results, expected):
        np.testing.assert_array_equal([r["values"] for r in results], expected)

    def assert_absent(self, session):
        self.assertIsNone(self.owner.db.execute(
            "SELECT id FROM sessions WHERE id=?", (session,)).fetchone())
        self.assertEqual(self.owner.db.execute(
            "SELECT COUNT(*) FROM events WHERE session=?", (session,)).fetchone()[0], 0)

    def reopen(self):
        self.owner.close()
        self.owner = Owner(self.path)

    def test_nested_division_replays_only_ancestral_frontiers_after_parent_finish(self):
        prefix = observations(100, 3, {0: 1})
        child_tail = observations(101, 3, {1: -1})
        grand_tail = observations(102, 3)
        self.advance("root", prefix)
        self.owner.divide("root", "child", "child-old", "control")
        self.advance("root", observations(103, 3, {0: 1}), 3)
        self.advance("child-old", child_tail, 3)
        self.owner.divide("child-old", "grand", "grand-old", "memory")
        self.advance("child-old", observations(104, 3, {0: 1}), 6)
        self.advance("grand-old", grand_tail, 6)
        self.owner.finish("root")
        self.owner.finish("child-old")

        candidate = candidate_with_exact_memory(self.base)
        self.owner.adopt("grand", candidate, 0, self.gate)
        with self.assertRaisesRegex(ValueError, "identity mismatch"):
            self.owner.continue_with_active("grand-old", "invalid-core-copy")
        self.assert_absent("invalid-core-copy")
        receipt = self.owner.replay_with_active("grand-old", "replayed")
        self.assertEqual(receipt["replayed_events"], 9)
        inherited = prefix + child_tail + grand_tail
        golden, state = forward(candidate, inherited)
        self.assertEqual((state.receipt, state.receipt_cursor), (-1, 4))
        self.assert_state_equal(self.owner.snapshot("replayed")[1], state)
        # The rewritten replay journal has new scope and new-model outputs at
        # every inherited index, not copied old-head result JSON.
        for i, (x, elapsed) in enumerate(inherited):
            result = self.owner.step("replayed", i, x, elapsed=elapsed)
            self.assertEqual((result["session"], result["model"], result["epoch"]),
                             ("replayed", candidate.identity, 1))
            np.testing.assert_array_equal(result["values"], golden[i])
        self.reopen()
        tail = observations(105, 3)
        expected, expected_state = forward(candidate, tail, state)
        self.assert_trace_equal(self.advance("replayed", tail, 9), expected)
        self.assert_state_equal(self.owner.snapshot("replayed")[1], expected_state)
        _, old_state = forward(self.base, inherited)
        old_expected, _ = forward(self.base, tail, old_state)
        self.assert_trace_equal(self.advance("grand-old", tail, 9), old_expected)

    def test_readout_lease_then_division_then_core_replay_preserves_input_ancestry(self):
        prefix = observations(200, 4, {0: 1})
        tail = observations(201, 3, {1: -1})
        self.advance("root", prefix)
        readout = candidate_from_knowledge(self.base)
        self.owner.adopt("parent", readout, 0, self.gate)
        self.owner.continue_with_active("root", "readout-lease")
        self.advance("readout-lease", tail, 4)
        self.owner.divide("readout-lease", "child", "child-old", "control")
        exact = candidate_with_exact_memory(readout)
        self.owner.adopt("child", exact, 0, self.gate)
        self.owner.replay_with_active("child-old", "child-replay")
        _, expected_state = forward(exact, prefix+tail)
        self.assert_state_equal(self.owner.snapshot("child-replay")[1], expected_state)
        suffix = observations(202, 2)
        expected, final = forward(exact, suffix, expected_state)
        self.assert_trace_equal(self.advance("child-replay", suffix, 7), expected)
        self.assert_state_equal(self.owner.snapshot("child-replay")[1], final)

    def test_missing_or_corrupt_ancestor_event_aborts_replay_and_source_still_runs(self):
        prefix = observations(300, 3, {1: -1})
        tail = observations(301, 2)
        self.advance("root", prefix)
        self.owner.divide("root", "child", "child-old", "memory")
        self.advance("child-old", tail, 3)
        candidate = candidate_with_exact_memory(self.base)
        self.owner.adopt("child", candidate, 0, self.gate)
        row = self.owner.db.execute(
            "SELECT * FROM events WHERE session='root' AND seq=1").fetchone()
        for fault in ("missing", "corrupt"):
            with self.subTest(fault=fault):
                self.owner.db.execute("DELETE FROM events WHERE session='root' AND seq=1")
                if fault == "corrupt":
                    broken = list(row)
                    raw = bytearray(broken[4])
                    raw[10] ^= 1
                    broken[4] = bytes(raw)
                    self.owner.db.execute("INSERT INTO events VALUES(?,?,?,?,?,?)", broken)
                with self.assertRaisesRegex(ValueError, "prefix incomplete|input identity mismatch"):
                    self.owner.replay_with_active("child-old", "bad-"+fault)
                self.assert_absent("bad-"+fault)
                self.owner.db.execute("DELETE FROM events WHERE session='root' AND seq=1")
                self.owner.db.execute("INSERT INTO events VALUES(?,?,?,?,?,?)", row)
        suffix = observations(302, 1)
        _, original = forward(self.base, prefix+tail)
        expected, _ = forward(self.base, suffix, original)
        self.assert_trace_equal(self.advance("child-old", suffix, 5), expected)
        self.owner.replay_with_active("child-old", "recovered")
        _, recovered = forward(candidate, prefix+tail+suffix)
        self.assert_state_equal(self.owner.snapshot("recovered")[1], recovered)

    def test_two_owners_competing_adoption_have_one_winner_and_old_lease_is_pinned(self):
        prefix = observations(400, 3, {0: 1})
        self.advance("root", prefix)
        candidates = [candidate_from_knowledge(self.base),
                      candidate_with_exact_memory(self.base)]
        barrier = Barrier(2)

        def worker(candidate):
            owner = Owner(self.path)
            try:
                barrier.wait(timeout=10)
                try:
                    epoch = owner.adopt("parent", candidate, 0, self.gate)
                    return ("accepted", candidate.identity, epoch)
                except ValueError as error:
                    return ("rejected", candidate.identity, str(error))
            finally:
                owner.close()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(worker, candidates))
        winners = [r for r in results if r[0] == "accepted"]
        losers = [r for r in results if r[0] == "rejected"]
        self.assertEqual((len(winners), len(losers)), (1, 1))
        self.assertIn("stale candidate", losers[0][2])
        self.assertEqual(winners[0][2], 1)
        winner = next(c for c in candidates if c.identity == winners[0][1])
        self.assertEqual(self.owner.active("parent")["model"], winner.identity)
        self.assertEqual(self.owner.db.execute(
            "SELECT COUNT(*) FROM lineage WHERE cell='parent'").fetchone()[0], 2)
        self.assertIsNone(self.owner.db.execute(
            "SELECT id FROM models WHERE id=?", (losers[0][1],)).fetchone())
        self.owner.begin("parent", "fresh")
        expected, final = forward(winner, prefix)
        self.assert_trace_equal(self.advance("fresh", prefix), expected)
        self.assert_state_equal(self.owner.snapshot("fresh")[1], final)
        suffix = observations(401, 2)
        _, old_state = forward(self.base, prefix)
        old_expected, _ = forward(self.base, suffix, old_state)
        self.assert_trace_equal(self.advance("root", suffix, 3), old_expected)

    def test_two_owners_same_event_deduplicate_or_reject_conflicting_input(self):
        prefix = observations(500, 3, {0: -1})
        suffix = observations(501, 1)
        for conflict in (False, True):
            with self.subTest(conflict=conflict):
                session = "race-"+str(conflict)
                self.owner.begin("parent", session)
                self.advance(session, prefix)
                x, elapsed = suffix[0]
                other = x.copy()
                if conflict:
                    other[1] += .02
                requests = [(x, elapsed), (other, elapsed)]
                barrier = Barrier(2)

                def worker(request):
                    owner = Owner(self.path)
                    try:
                        barrier.wait(timeout=10)
                        try:
                            return owner.step(session, 3, request[0], elapsed=request[1])
                        except ValueError as error:
                            return str(error)
                    finally:
                        owner.close()

                with ThreadPoolExecutor(max_workers=2) as pool:
                    results = list(pool.map(worker, requests))
                accepted = [i for i, r in enumerate(results) if isinstance(r, dict)]
                self.assertEqual(len(accepted), 1 if conflict else 2)
                if conflict:
                    self.assertIn("different input", results[1-accepted[0]])
                else:
                    self.assertEqual(results[0], results[1])
                expected, state = forward(self.base, prefix+[requests[accepted[0]]])
                np.testing.assert_array_equal(results[accepted[0]]["values"], expected[-1])
                self.assert_state_equal(self.owner.snapshot(session)[1], state)
                self.assertEqual(self.owner.db.execute(
                    "SELECT COUNT(*) FROM events WHERE session=?", (session,)).fetchone()[0], 4)
                after = observations(502, 1)
                expected, _ = forward(self.base, after, state)
                self.assert_trace_equal(self.advance(session, after, 4), expected)

    def test_step_failure_after_event_insert_rolls_back_event_and_state(self):
        prefix = observations(600, 3, {0: 1})
        suffix = observations(601, 1)
        self.advance("root", prefix)
        original = self.owner.snapshot("root")
        self.owner.db.executescript("""
        CREATE TRIGGER fail_progress BEFORE UPDATE OF cursor ON sessions
        WHEN NEW.id='root' AND NEW.cursor=4
        BEGIN SELECT RAISE(ABORT, 'injected progress failure'); END;
        """)
        with self.assertRaisesRegex(sqlite3.IntegrityError, "injected progress failure"):
            self.advance("root", suffix, 3)
        self.assertEqual(self.owner.snapshot("root")[0], original[0])
        self.assert_state_equal(self.owner.snapshot("root")[1], original[1])
        self.assertIsNone(self.owner.db.execute(
            "SELECT seq FROM events WHERE session='root' AND seq=3").fetchone())
        self.owner.db.execute("DROP TRIGGER fail_progress")
        self.reopen()
        expected, state = forward(self.base, suffix, original[1])
        result = self.advance("root", suffix, 3)
        self.assert_trace_equal(result, expected)
        self.assert_state_equal(self.owner.snapshot("root")[1], state)
        self.assertEqual(self.advance("root", suffix, 3), result)

    def test_adoption_failure_after_model_insert_and_cell_update_has_no_publication(self):
        prefix = observations(700, 3, {0: -1})
        self.advance("root", prefix)
        before = self.owner.snapshot("root")
        candidate = candidate_with_exact_memory(self.base)
        self.owner.db.executescript("""
        CREATE TRIGGER fail_lineage BEFORE INSERT ON lineage
        WHEN NEW.cell='parent' AND NEW.epoch=1
        BEGIN SELECT RAISE(ABORT, 'injected lineage failure'); END;
        """)
        with self.assertRaisesRegex(sqlite3.IntegrityError, "injected lineage failure"):
            self.owner.adopt("parent", candidate, 0, self.gate)
        self.assertEqual(self.owner.active("parent"),
                         dict(epoch=0, model=self.base.identity, role="stem"))
        self.assert_state_equal(self.owner.snapshot("root")[1], before[1])
        self.assertIsNone(self.owner.db.execute(
            "SELECT id FROM models WHERE id=?", (candidate.identity,)).fetchone())
        # A candidate may have entered the RAM cache before SQL rollback; it
        # must still be impossible to consume it without a committed row.
        with self.assertRaisesRegex(ValueError, "unknown or revoked"):
            self.owner._model(candidate.identity)
        self.owner.db.execute("DROP TRIGGER fail_lineage")
        self.assertEqual(self.owner.adopt("parent", candidate, 0, self.gate), 1)
        self.owner.replay_with_active("root", "after-retry")
        _, expected = forward(candidate, prefix)
        self.assert_state_equal(self.owner.snapshot("after-retry")[1], expected)
        suffix = observations(701, 1)
        values, _ = forward(candidate, suffix, expected)
        self.assert_trace_equal(self.advance("after-retry", suffix, 3), values)

    def test_mid_replay_failure_removes_partial_session_and_all_replayed_events(self):
        events = observations(800, 8, {1: 1, 5: -1})
        self.advance("root", events)
        original = self.owner.snapshot("root")
        candidate = candidate_with_exact_memory(self.base)
        self.owner.adopt("parent", candidate, 0, self.gate)
        self.owner.db.executescript("""
        CREATE TRIGGER fail_replay BEFORE INSERT ON events
        WHEN NEW.session='replayed' AND NEW.seq=4
        BEGIN SELECT RAISE(ABORT, 'injected replay failure'); END;
        """)
        with self.assertRaisesRegex(sqlite3.IntegrityError, "injected replay failure"):
            self.owner.replay_with_active("root", "replayed")
        self.assert_absent("replayed")
        self.assert_state_equal(self.owner.snapshot("root")[1], original[1])
        self.assertEqual(self.owner.active("parent")["epoch"], 1)
        self.owner.db.execute("DROP TRIGGER fail_replay")
        self.reopen()
        self.owner.replay_with_active("root", "replayed")
        _, state = forward(candidate, events)
        self.assert_state_equal(self.owner.snapshot("replayed")[1], state)
        suffix = observations(801, 2)
        expected, final = forward(candidate, suffix, state)
        self.assert_trace_equal(self.advance("replayed", suffix, 8), expected)
        self.assert_state_equal(self.owner.snapshot("replayed")[1], final)

    def test_division_session_collision_rolls_back_new_cell_and_lineage(self):
        events = observations(900, 4, {0: -1})
        self.advance("root", events)
        _, state = forward(self.base, events)
        with self.assertRaises(sqlite3.IntegrityError):
            self.owner.divide("root", "must-not-exist", "root", "memory")
        self.assertIsNone(self.owner.db.execute(
            "SELECT id FROM cells WHERE id='must-not-exist'").fetchone())
        self.assertEqual(self.owner.db.execute(
            "SELECT COUNT(*) FROM lineage WHERE cell='must-not-exist'").fetchone()[0], 0)
        self.assert_state_equal(self.owner.snapshot("root")[1], state)
        suffix = observations(901, 1)
        expected, _ = forward(self.base, suffix, state)
        self.assert_trace_equal(self.advance("root", suffix, 4), expected)

    def test_tightened_receipt_domain_cannot_reinterpret_incompatible_history(self):
        events = observations(950, 5, {0: 1, 3: .125})
        self.advance("root", events)
        original = self.owner.snapshot("root")
        candidate = candidate_with_exact_memory(self.base)
        self.owner.adopt("parent", candidate, 0, self.gate)
        # The old numeric encoder admitted .125. The exact receipt profile
        # admits only -1, 0, +1 and must abort after doing the earlier forwards.
        with self.assertRaisesRegex(ValueError, "receipt coordinate"):
            self.owner.replay_with_active("root", "invalid-domain")
        self.assert_absent("invalid-domain")
        self.assert_state_equal(self.owner.snapshot("root")[1], original[1])
        suffix = observations(951, 1)
        expected, _ = forward(self.base, suffix, original[1])
        self.assert_trace_equal(self.advance("root", suffix, 5), expected)
        self.owner.begin("parent", "new-domain")
        valid = observations(952, 3, {0: -1})
        expected, state = forward(candidate, valid)
        self.assert_trace_equal(self.advance("new-domain", valid), expected)
        self.assert_state_equal(self.owner.snapshot("new-domain")[1], state)


if __name__ == "__main__":
    unittest.main()
