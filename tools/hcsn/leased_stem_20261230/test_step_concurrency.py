"""Real SQLite and HCSN transitions; barriers control interleavings, not outputs."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
import json
import sqlite3
import tempfile
from threading import Barrier, Event, current_thread
import unittest
from unittest.mock import patch

import numpy as np

from .model import Stem
from .owner import Evaluation, Owner


class StepConcurrencyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = Stem.direct("smoke", backend="numpy")

    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="owner-step-")
        self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name) / "owner.sqlite3"
        self.owner = Owner(self.path)
        self.addCleanup(self.owner.close)
        self.owner.register("cell", "stem", self.base)
        self.owner.begin("cell", "episode")
        self.inputs = np.linspace(-.3, .3, 32)

    def worker_step(self, inputs, *, elapsed=.25):
        worker = Owner(self.path)
        try:
            return worker.step("episode", 0, inputs, elapsed=elapsed)
        finally:
            worker.close()

    def persisted(self):
        return self.owner.db.execute(
            "SELECT cursor,closed FROM sessions WHERE id='episode'"
        ).fetchone(), self.owner.db.execute(
            "SELECT seq,input,result,elapsed FROM events WHERE session='episode' ORDER BY seq"
        ).fetchall()

    @contextmanager
    def delayed(self, inputs=None, *, elapsed=.25):
        entered, release = Event(), Event()
        original = Stem.step

        def wait_then_compute(model, values, state=None, **kwargs):
            if current_thread().name.startswith("delayed-forward"):
                entered.set()
                if not release.wait(5):
                    raise TimeoutError("controlled forward release")
            return original(model, values, state, **kwargs)

        values = self.inputs if inputs is None else inputs
        with patch.object(Stem, "step", wait_then_compute):
            with ThreadPoolExecutor(max_workers=1, thread_name_prefix="delayed-forward") as pool:
                future = pool.submit(self.worker_step, values, elapsed=elapsed)
                try:
                    self.assertTrue(entered.wait(5), "forward entered")
                    yield future
                finally:
                    release.set()

    def writer_observation(self, *, expected_locked):
        ready, go, done = Event(), Event(), Event()
        observed = {}
        original = Stem.step

        def writer():
            second = Owner(self.path)
            try:
                second.db.execute("PRAGMA busy_timeout=100")
                ready.set()
                if not go.wait(5):
                    raise TimeoutError("forward entry")
                try:
                    second.register("other", "stem", self.base)
                    observed["registered"] = True
                except sqlite3.OperationalError as error:
                    observed["error"] = str(error)
            finally:
                second.close()
                done.set()

        def forward(model, values, state=None, **kwargs):
            observed["forward_holds_write_transaction"] = self.owner.db.in_transaction
            go.set()
            self.assertTrue(done.wait(5), "other writer completed")
            return original(model, values, state, **kwargs)

        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(writer)
            self.assertTrue(ready.wait(5))
            with patch.object(Stem, "step", forward):
                result = self.owner.step("episode", 0, self.inputs, elapsed=.25)
            future.result(timeout=5)
        self.assertEqual(observed["forward_holds_write_transaction"], expected_locked)
        if expected_locked:
            self.assertEqual(observed.get("error"), "database is locked")
            self.assertNotIn("registered", observed)
        else:
            self.assertEqual(observed.get("registered"), True)
            self.assertNotIn("error", observed)
        expected, _, _ = self.base.step(self.inputs, elapsed=.25)
        np.testing.assert_array_equal(result["values"], expected)
        return observed

    def test_unrelated_writer_completes_during_forward(self):
        self.writer_observation(expected_locked=False)

    def test_concurrent_same_event_publishes_once(self):
        entered = Barrier(2)
        original = Stem.step

        def simultaneous(model, values, state=None, **kwargs):
            entered.wait(timeout=5)
            return original(model, values, state, **kwargs)

        with patch.object(Stem, "step", simultaneous):
            with ThreadPoolExecutor(max_workers=2) as pool:
                first = pool.submit(self.worker_step, self.inputs)
                second = pool.submit(self.worker_step, self.inputs)
                results = [first.result(timeout=10), second.result(timeout=10)]
        self.assertEqual(results[0], results[1])
        state, events = self.persisted()
        self.assertEqual(state, (1, 0))
        self.assertEqual(len(events), 1)
        self.assertEqual(json.loads(events[0][2]), results[0])
        np.testing.assert_array_equal(np.frombuffer(events[0][1], dtype="<f8"), self.inputs)

    def test_conflicting_same_sequence_has_one_winner(self):
        entered = Barrier(2)
        original = Stem.step

        def simultaneous(model, values, state=None, **kwargs):
            entered.wait(timeout=5)
            return original(model, values, state, **kwargs)

        def call(values):
            try:
                return self.worker_step(values)
            except ValueError as error:
                return str(error)

        with patch.object(Stem, "step", simultaneous):
            with ThreadPoolExecutor(max_workers=2) as pool:
                futures = [pool.submit(call, x) for x in (self.inputs, -self.inputs)]
                results = [f.result(timeout=10) for f in futures]
        self.assertEqual(sum(isinstance(x, dict) for x in results), 1)
        self.assertIn("same event index with different input", results)
        state, events = self.persisted()
        self.assertEqual((state, len(events)), ((1, 0), 1))
        actual, _, _ = self.base.step(np.frombuffer(events[0][1], dtype="<f8"), elapsed=.25)
        np.testing.assert_array_equal(json.loads(events[0][2])["values"], actual)

    def test_revocation_during_forward_prevents_publication(self):
        with self.delayed() as future:
            self.owner.revoke(self.base.identity)
        with self.assertRaisesRegex(ValueError, "revoked"):
            future.result()
        self.assertEqual(self.persisted(), ((0, 0), []))

    def test_finish_during_forward_prevents_publication(self):
        with self.delayed() as future:
            self.owner.finish("episode")
        with self.assertRaisesRegex(ValueError, "closed"):
            future.result()
        self.assertEqual(self.persisted(), ((0, 1), []))

    def test_new_active_version_preserves_inflight_lease(self):
        weights = self.base.readout.copy()
        weights[12, -1] += np.float32(.02)
        candidate = self.base.replace_readout(weights)
        with self.delayed() as future:
            self.owner.adopt("cell", candidate, 0,
                             lambda old, new: Evaluation(1., 0., 0., 1, "transaction-fixture"))
            active = self.owner.begin("cell", "new-episode")
        old_result = future.result()
        new_result = self.owner.step("new-episode", 0, self.inputs, elapsed=.25)
        self.assertEqual((old_result["epoch"], old_result["model"]), (0, self.base.identity))
        self.assertEqual((active["epoch"], new_result["model"]), (1, candidate.identity))
        expected, _, _ = self.base.step(self.inputs, elapsed=.25)
        np.testing.assert_array_equal(old_result["values"], expected)
        self.assertNotEqual(old_result["values"], new_result["values"])

    def test_late_duplicate_does_not_replace_later_state(self):
        with self.delayed() as future:
            first = self.owner.step("episode", 0, self.inputs, elapsed=.25)
            second = self.owner.step("episode", 1, -self.inputs, elapsed=.4)
            before = self.persisted()
            before_state = self.owner.db.execute(
                "SELECT state,state_sha FROM sessions WHERE id='episode'"
            ).fetchone()
        self.assertEqual(future.result(), first)
        self.assertEqual(self.persisted(), before)
        self.assertEqual(self.owner.db.execute(
            "SELECT state,state_sha FROM sessions WHERE id='episode'"
        ).fetchone(), before_state)
        self.assertEqual(second["sequence"], 1)

    def test_input_and_elapsed_are_frozen_before_forward(self):
        inputs = self.inputs.copy()
        elapsed = np.array(.25)
        expected, expected_state, _ = self.base.step(self.inputs, elapsed=.25)
        with self.delayed(inputs, elapsed=elapsed) as future:
            inputs[:] = .8
            elapsed[...] = .7
        result = future.result()
        np.testing.assert_array_equal(result["values"], expected)
        _, events = self.persisted()
        self.assertEqual(events[0][3], .25)
        np.testing.assert_array_equal(np.frombuffer(events[0][1], dtype="<f8"), self.inputs)
        _, actual_state = self.owner.snapshot("episode")
        self.assertEqual(actual_state.physical_time, expected_state.physical_time)
        self.assertEqual(self.owner.step("episode", 0, self.inputs, elapsed=.25), result)

    def test_forward_failure_leaves_no_event_or_state_change(self):
        before = self.owner.db.execute("SELECT * FROM sessions").fetchall()
        with patch.object(Stem, "step", side_effect=RuntimeError("numerical backend failure")):
            with self.assertRaisesRegex(RuntimeError, "numerical backend"):
                self.owner.step("episode", 0, self.inputs, elapsed=.25)
        self.assertEqual(self.persisted(), ((0, 0), []))
        self.assertEqual(self.owner.db.execute("SELECT * FROM sessions").fetchall(), before)
        self.assertFalse(self.owner.db.in_transaction)



if __name__ == "__main__":
    unittest.main()
