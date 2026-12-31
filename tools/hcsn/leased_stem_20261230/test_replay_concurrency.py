"""Real SQLite/HCSN replay; barriers change scheduling, never model outputs."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
import sqlite3
import tempfile
from threading import Barrier, Event, current_thread
import unittest
from unittest.mock import patch

import numpy as np

from .model import Stem
from .owner import Evaluation, Owner


class ReplayConcurrencyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = Stem.direct("smoke", backend="numpy")

    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="owner-replay-")
        self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name) / "owner.sqlite3"
        self.owner = Owner(self.path)
        self.addCleanup(self.owner.close)
        self.owner.register("cell", "stem", self.base)
        self.owner.begin("cell", "episode")
        self.inputs = [np.linspace(-.3, .3, 32), np.linspace(.2, -.1, 32)]
        self.elapsed = [.25, .4]
        for i, x in enumerate(self.inputs):
            self.owner.step("episode", i, x, elapsed=self.elapsed[i])

    def worker_replay(self, source="episode", target="replayed"):
        owner = Owner(self.path)
        try:
            return owner.replay_with_active(source, target)
        finally:
            owner.close()

    def assert_absent(self, target="replayed"):
        self.assertIsNone(self.owner.db.execute(
            "SELECT id FROM sessions WHERE id=?", (target,)
        ).fetchone())
        self.assertEqual(self.owner.db.execute(
            "SELECT COUNT(*) FROM events WHERE session=?", (target,)
        ).fetchone()[0], 0)

    def assert_replay(self, target="replayed", model=None):
        model = self.base if model is None else model
        state = model.initial()
        for i, x in enumerate(self.inputs):
            values, state, _ = model.step(x, state, elapsed=self.elapsed[i])
            event = self.owner.step(target, i, x, elapsed=self.elapsed[i])
            self.assertEqual(event["model"], model.identity)
            np.testing.assert_array_equal(event["values"], values)
        actual = self.owner.snapshot(target)[1]
        self.assertEqual((actual.core_id, actual.cursor, actual.physical_time,
                          actual.receipt, actual.receipt_cursor),
                         (state.core_id, state.cursor, state.physical_time,
                          state.receipt, state.receipt_cursor))
        for field in ("boundary", "ready", "memory"):
            np.testing.assert_array_equal(getattr(actual, field), getattr(state, field))

    @contextmanager
    def delayed(self, source="episode"):
        entered, release = Event(), Event()
        original = Stem.step

        def wait_then_compute(model, values, state=None, **kwargs):
            if current_thread().name.startswith("delayed-replay") and not entered.is_set():
                entered.set()
                if not release.wait(5):
                    raise TimeoutError("controlled replay release")
            return original(model, values, state, **kwargs)

        with patch.object(Stem, "step", wait_then_compute):
            with ThreadPoolExecutor(max_workers=1, thread_name_prefix="delayed-replay") as pool:
                future = pool.submit(self.worker_replay, source)
                try:
                    self.assertTrue(entered.wait(5), "replay forward entered")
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
                    raise TimeoutError("replay start")
                try:
                    second.register("other-cell", "independent", self.base)
                    observed["completed"] = True
                except sqlite3.OperationalError as error:
                    observed["error"] = str(error)
                finally:
                    done.set()
            finally:
                second.close()

        def run_after_writer(model, values, state=None, **kwargs):
            go.set()
            if not done.wait(5):
                raise TimeoutError("unrelated writer completion")
            return original(model, values, state, **kwargs)

        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(writer)
            try:
                self.assertTrue(ready.wait(5), "independent connection ready")
                with patch.object(Stem, "step", run_after_writer):
                    receipt = self.owner.replay_with_active("episode", "replayed")
            finally:
                go.set()
            future.result()
        self.assertEqual(receipt["replayed_events"], 2)
        self.assert_replay()
        if expected_locked:
            self.assertEqual(observed, {"error": "database is locked"})
        else:
            self.assertEqual(observed, {"completed": True})
            self.assertEqual(self.owner.active("other-cell")["model"], self.base.identity)
        return observed

    def test_unrelated_writer_completes_during_replay(self):
        self.writer_observation(expected_locked=False)

    def test_source_advance_rejects_stale_replay(self):
        with self.delayed() as future:
            self.owner.step("episode", 2, -self.inputs[0], elapsed=.1)
        with self.assertRaisesRegex(ValueError, "replay source frontier"):
            future.result()
        self.assert_absent()
        self.assertEqual(self.owner.snapshot("episode")[1].cursor, 3)

    def test_same_model_new_active_epoch_rejects_replay(self):
        with self.delayed() as future:
            self.owner.rollback("cell", 0, self.base.identity)
        with self.assertRaisesRegex(ValueError, "active version changed"):
            future.result()
        self.assert_absent()
        self.assertEqual(self.owner.active("cell")["epoch"], 1)

    def test_target_revocation_prevents_publication(self):
        weights = self.base.readout.copy()
        weights[0, 0] += .01
        candidate = self.base.replace_readout(weights)
        self.owner.adopt("cell", candidate, 0,
                         lambda old, new: Evaluation(2., 1., 0., 1, "replay-fixture"))
        with self.delayed() as future:
            self.owner.revoke(candidate.identity)
        with self.assertRaisesRegex(ValueError, "revoked model"):
            future.result()
        self.assert_absent()
        self.assertEqual(self.owner.snapshot("episode")[1].cursor, 2)

    def test_source_finish_prevents_publication(self):
        with self.delayed() as future:
            self.owner.finish("episode")
        with self.assertRaisesRegex(ValueError, "closed episode"):
            future.result()
        self.assert_absent()

    def test_changed_valid_ancestral_prefix_is_rejected(self):
        self.owner.register("alternate-cell", "stem", self.base)
        self.owner.begin("alternate-cell", "alternate-prefix")
        for i, x in enumerate(self.inputs):
            self.owner.step("alternate-prefix", i, -x, elapsed=self.elapsed[i])
        self.owner.divide("episode", "child", "child-old", "memory")
        with self.delayed("child-old") as future:
            with self.owner.transaction():
                self.owner.db.execute(
                    "UPDATE sessions SET parent_session=? WHERE id=?",
                    ("alternate-prefix", "child-old"))
        with self.assertRaisesRegex(ValueError, "retained event prefix changed"):
            future.result()
        self.assert_absent()
        self.assertEqual(self.owner.snapshot("child-old")[1].cursor, 2)

    def test_finished_ancestor_does_not_change_retained_prefix(self):
        self.owner.divide("episode", "child", "child-old", "memory")
        with self.delayed("child-old") as future:
            self.owner.finish("episode")
        self.assertEqual(future.result()["replayed_events"], 2)
        self.assert_replay()

    def test_competing_replays_have_one_destination(self):
        barrier, arrived = Barrier(2), set()
        original = Stem.step

        def synchronized(model, values, state=None, **kwargs):
            name = current_thread().name
            if name.startswith("competing-replay") and name not in arrived:
                arrived.add(name)
                barrier.wait(5)
            return original(model, values, state, **kwargs)

        def compete():
            try:
                return ("ok", self.worker_replay())
            except sqlite3.IntegrityError as error:
                return ("collision", str(error))

        with patch.object(Stem, "step", synchronized):
            with ThreadPoolExecutor(max_workers=2, thread_name_prefix="competing-replay") as pool:
                results = list(pool.map(lambda _: compete(), range(2)))
        self.assertEqual(sorted(x[0] for x in results), ["collision", "ok"])
        self.assertEqual(self.owner.db.execute(
            "SELECT COUNT(*) FROM events WHERE session='replayed'"
        ).fetchone()[0], 2)
        self.assert_replay()

    def test_publication_failure_rolls_back_all_replayed_events(self):
        self.owner.db.executescript("""
        CREATE TRIGGER reject_replayed_update BEFORE UPDATE ON sessions
        WHEN NEW.id = 'replayed'
        BEGIN SELECT RAISE(ABORT, 'controlled replay publication failure'); END;
        """)
        with self.assertRaisesRegex(sqlite3.IntegrityError, "controlled replay publication"):
            self.owner.replay_with_active("episode", "replayed")
        self.assert_absent()
        self.assertFalse(self.owner.db.in_transaction)
        self.assertEqual(self.owner.snapshot("episode")[1].cursor, 2)


if __name__ == "__main__":
    unittest.main()
