"""Lifecycle integration tests on actual nonzero HCSN and theta states.

Seeds generate test inputs only. DirectProgram supplies every initial weight;
candidate edits use the repository's retained-readout solver. The held-out
numeric correction is an evaluator fixture, not a semantic capability claim.
"""
from dataclasses import replace
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

import numpy as np

from .model import Stem
from .owner import Evaluation, Owner, decode_state, encode_state


class OwnerLifecycleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = Stem.direct("smoke", backend="numpy")
        rng = np.random.default_rng(20261230)
        cls.inputs = rng.uniform(-.7, .7, (20, 32))
        cls.elapsed = [.17 + .03 * i for i in range(len(cls.inputs))]

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.path = Path(self.directory.name) / "owner.sqlite3"
        self.owner = Owner(self.path)
        self.owner.register("parent", "stem", self.base)
        self.owner.begin("parent", "parent-episode")

    def tearDown(self):
        self.owner.close()
        self.directory.cleanup()

    def trace(self, model, start=0, end=None, state=None):
        end = len(self.inputs) if end is None else end
        outputs, features = [], []
        for i in range(start, end):
            output, state, key = model.step(self.inputs[i], state, elapsed=self.elapsed[i])
            outputs.append(output)
            features.append(key)
        return np.asarray(outputs), np.asarray(features), state

    def advance(self, session, start, end):
        return [self.owner.step(session, i, self.inputs[i], elapsed=self.elapsed[i])
                for i in range(start, end)]

    def assert_state_equal(self, actual, expected):
        self.assertEqual((actual.core_id, actual.cursor, actual.physical_time),
                         (expected.core_id, expected.cursor, expected.physical_time))
        for field in ("boundary", "ready", "memory"):
            np.testing.assert_array_equal(getattr(actual, field), getattr(expected, field))

    def candidate(self, model=None, scale=1.):
        model = self.base if model is None else model
        _, keys, _ = self.trace(model)
        shift = scale * np.array([.025, -.012, .008, .016])
        targets = keys[5:8] @ model.readout[12:16].T + shift
        candidate, metrics = model.edit("CTRL", keys[5:8], targets, keys[:3])

        def evaluate(old, new):
            # Future observations are not in either the edit or protected rows.
            old_y, _, _ = self.trace(old)
            new_y, _, _ = self.trace(new)
            target = old_y[9:, 12:16] + shift
            retained = np.r_[0:12, 16:28]
            return Evaluation(
                old_loss=float(np.mean((old_y[9:, 12:16] - target)**2)),
                new_loss=float(np.mean((new_y[9:, 12:16] - target)**2)),
                retained_error=float(np.max(abs(new_y[9:, retained] - old_y[9:, retained]))),
                independent_cases=len(old_y[9:]),
                protocol="unittest-held-out-numeric-correction-v1",
            )

        return candidate, evaluate, metrics

    def test_full_nonzero_state_roundtrip_and_immutable_parameters(self):
        outputs, _, state = self.trace(self.base, end=8)
        self.assertGreater(float(np.linalg.norm(outputs)), 0.)
        self.assertEqual(state.boundary.shape, (2, 64))
        self.assertEqual(state.ready.shape, (2, 64))
        self.assertEqual(state.memory.shape, (4, 15))
        for field in ("boundary", "ready", "memory"):
            self.assertGreater(float(np.linalg.norm(getattr(state, field) - .5)), .01)
            with self.assertRaises(ValueError):
                getattr(state, field).flat[0] = .1
        self.assertAlmostEqual(state.physical_time, sum(self.elapsed[:8]), places=14)
        restored_state = decode_state(encode_state(state))
        restored_model = Stem.loads(self.base.dumps())
        self.assert_state_equal(restored_state, state)
        self.assertEqual(restored_model.identity, self.base.identity)
        expected, _, expected_state = self.trace(self.base, 8, 12, state)
        actual, _, actual_state = self.trace(restored_model, 8, 12, restored_state)
        np.testing.assert_array_equal(actual, expected)
        self.assert_state_equal(actual_state, expected_state)
        with self.assertRaises(AttributeError):
            restored_model.readout = restored_model.readout.copy()
        with self.assertRaises(ValueError):
            restored_model.readout.setflags(write=True)
        with self.assertRaises(TypeError):
            restored_model.core["input_projection.bias"] = np.zeros(64)

    def test_actual_retained_solver_changes_only_readout_and_preserves_state(self):
        candidate, evaluate, metrics = self.candidate()
        self.assertEqual(candidate.core_id, self.base.core_id)
        self.assertNotEqual(candidate.identity, self.base.identity)
        self.assertEqual(candidate.parent, self.base.identity)
        self.assertLess(metrics["stored_edit_error"], 2e-5)
        self.assertLess(metrics["stored_protect_error"], 2e-6)
        _, _, frontier = self.trace(self.base, end=6)
        old, old_state, old_key = self.base.step(self.inputs[6], frontier, elapsed=self.elapsed[6])
        new, new_state, new_key = candidate.step(self.inputs[6], frontier, elapsed=self.elapsed[6])
        self.assert_state_equal(new_state, old_state)
        np.testing.assert_array_equal(new_key, old_key)
        np.testing.assert_array_equal(new[np.r_[0:12, 16:28]], old[np.r_[0:12, 16:28]])
        self.assertGreater(float(np.linalg.norm(new[12:16] - old[12:16])), .01)
        result = evaluate(self.base, candidate)
        self.assertLess(result.new_loss, result.old_loss)
        self.assertEqual(result.retained_error, 0.)

    def test_adoption_old_and_new_leases_and_cold_recovery_match_full_replay(self):
        self.advance("parent-episode", 0, 6)
        old_meta, frontier = self.owner.snapshot("parent-episode")
        candidate, evaluate, _ = self.candidate()
        self.assertEqual(self.owner.adopt("parent", candidate, 0, evaluate), 1)
        self.owner.continue_with_active("parent-episode", "new-lease")
        new_meta, continued = self.owner.snapshot("new-lease")
        self.assert_state_equal(continued, frontier)
        self.assertEqual((old_meta["epoch"], old_meta["model"]), (0, self.base.identity))
        self.assertEqual((new_meta["epoch"], new_meta["model"]), (1, candidate.identity))
        self.owner.begin("parent", "fresh-lease")
        _, fresh = self.owner.snapshot("fresh-lease")
        self.assertEqual(fresh.cursor, 0)

        old_result = self.advance("parent-episode", 6, 9)
        new_result = self.advance("new-lease", 6, 9)
        old_expected, _, old_state = self.trace(self.base, 6, 9, frontier)
        new_expected, _, new_state = self.trace(candidate, 6, 9, frontier)
        np.testing.assert_array_equal([r["values"] for r in old_result], old_expected)
        np.testing.assert_array_equal([r["values"] for r in new_result], new_expected)
        self.assertTrue(all(r["model"] == self.base.identity and r["epoch"] == 0 for r in old_result))
        self.assertTrue(all(r["model"] == candidate.identity and r["epoch"] == 1 for r in new_result))
        self.assert_state_equal(old_state, new_state)

        self.owner.close()
        self.owner = Owner(self.path)
        restored_meta, restored = self.owner.snapshot("new-lease")
        self.assertEqual(restored_meta["model"], candidate.identity)
        self.assert_state_equal(restored, new_state)
        cold = self.advance("new-lease", 9, 12)
        expected, _, expected_state = self.trace(candidate, 9, 12, new_state)
        np.testing.assert_array_equal([r["values"] for r in cold], expected)
        self.assert_state_equal(self.owner.snapshot("new-lease")[1], expected_state)
        cold_old = self.advance("parent-episode", 9, 12)
        expected_old, _, _ = self.trace(self.base, 9, 12, old_state)
        np.testing.assert_array_equal([r["values"] for r in cold_old], expected_old)

    def test_same_shape_core_memory_and_encoder_edits_reject_old_state(self):
        edited, evaluate, _ = self.candidate()
        for kind in ("core", "rates", "encoder"):
            with self.subTest(kind=kind):
                core = dict(edited.core)
                rates = edited.rates
                encoder = edited.encoder
                if kind == "core":
                    value = core["blocks.0.out.weight"].copy()
                    value[0, 0] += np.float32(1e-7)
                    core["blocks.0.out.weight"] = value
                elif kind == "rates":
                    rates = rates * 1.000001
                else:
                    encoder += "-changed-contract"
                changed = Stem(edited.config, core, edited.readout, rates, edited.memory_weights,
                               encoder=encoder, parent=self.base.identity, contract=edited.contract)
                self.assertNotEqual(changed.core_id, self.base.core_id)
                cell, episode = "cell-" + kind, "episode-" + kind
                self.owner.register(cell, kind, self.base)
                self.owner.begin(cell, episode)
                self.advance(episode, 0, 6)
                _, old_state = self.owner.snapshot(episode)
                self.assertEqual(changed.initial().boundary.shape, old_state.boundary.shape)
                with self.assertRaisesRegex(ValueError, "identity mismatch"):
                    changed.step(self.inputs[6], old_state, elapsed=self.elapsed[6])
                self.owner.adopt(cell, changed, 0, evaluate)
                with self.assertRaisesRegex(ValueError, "identity mismatch"):
                    self.owner.continue_with_active(episode, "invalid-" + kind)
                with self.assertRaisesRegex(ValueError, "unknown or closed"):
                    self.owner.snapshot("invalid-" + kind)
                # Failed migration leaves the old lease functional and untouched.
                self.assert_state_equal(self.owner.snapshot(episode)[1], old_state)
                self.advance(episode, 6, 7)
                self.owner.begin(cell, "fresh-" + kind)
                result = self.advance("fresh-" + kind, 0, 1)[0]
                self.assertEqual(result["core"], changed.core_id)

    def test_division_clones_leased_frontier_and_siblings_remain_isolated(self):
        self.advance("parent-episode", 0, 6)
        _, parent_state = self.owner.snapshot("parent-episode")
        candidate, evaluate, _ = self.candidate()
        self.owner.adopt("parent", candidate, 0, evaluate)
        self.owner.divide("parent-episode", "child-a", "a-old", "control")
        self.owner.divide("parent-episode", "child-b", "b-old", "memory")
        for child, episode in (("child-a", "a-old"), ("child-b", "b-old")):
            self.assertEqual(self.owner.active(child)["model"], self.base.identity)
            self.assert_state_equal(self.owner.snapshot(episode)[1], parent_state)
        self.owner.adopt("child-a", candidate, 0, evaluate)
        self.owner.continue_with_active("a-old", "a-new")
        self.advance("a-new", 6, 9)
        for episode in ("parent-episode", "a-old", "b-old"):
            self.assert_state_equal(self.owner.snapshot(episode)[1], parent_state)
        self.assertEqual(self.owner.active("child-b")["model"], self.base.identity)
        sibling = self.advance("b-old", 6, 9)
        expected, _, _ = self.trace(self.base, 6, 9, parent_state)
        np.testing.assert_array_equal([r["values"] for r in sibling], expected)
        self.owner.rollback("child-a", 1, self.base.identity)
        self.assertEqual(self.owner.active("parent")["model"], candidate.identity)
        self.assertEqual(self.owner.active("child-b")["epoch"], 0)
        self.assertEqual(self.owner.snapshot("a-new")[0]["model"], candidate.identity)

    def test_event_retries_are_deduplicated_across_adoption_and_restart(self):
        results = self.advance("parent-episode", 0, 4)
        _, before = self.owner.snapshot("parent-episode")
        candidate, evaluate, _ = self.candidate()
        self.owner.adopt("parent", candidate, 0, evaluate)
        retry = self.owner.step("parent-episode", 3, self.inputs[3], elapsed=self.elapsed[3])
        self.assertEqual(retry, results[3])
        self.assert_state_equal(self.owner.snapshot("parent-episode")[1], before)
        wrong = self.inputs[3].copy()
        wrong[0] += .01
        with self.assertRaisesRegex(ValueError, "different input"):
            self.owner.step("parent-episode", 3, wrong, elapsed=self.elapsed[3])
        with self.assertRaisesRegex(ValueError, "different input"):
            self.owner.step("parent-episode", 3, self.inputs[3], elapsed=self.elapsed[3] + .01)
        with self.assertRaisesRegex(ValueError, "out-of-order"):
            self.owner.step("parent-episode", 5, self.inputs[5], elapsed=self.elapsed[5])
        self.assert_state_equal(self.owner.snapshot("parent-episode")[1], before)
        self.owner.close()
        self.owner = Owner(self.path)
        self.assertEqual(self.owner.step("parent-episode", 3, self.inputs[3], elapsed=self.elapsed[3]),
                         results[3])
        self.assert_state_equal(self.owner.snapshot("parent-episode")[1], before)
        self.advance("parent-episode", 4, 5)
        self.assertEqual(self.owner.snapshot("parent-episode")[1].cursor, 5)

    def test_stale_candidates_and_rollbacks_do_not_change_active_state(self):
        first, evaluate, _ = self.candidate()
        stale, _, _ = self.candidate(scale=.75)
        self.owner.adopt("parent", first, 0, evaluate)
        self.owner.begin("parent", "accepted-lease")
        self.advance("accepted-lease", 0, 6)
        active = self.owner.active("parent")
        evaluator = Mock(side_effect=AssertionError("stale candidate reached evaluator"))
        for epoch in (0, 1):
            with self.subTest(expected_epoch=epoch):
                with self.assertRaisesRegex(ValueError, "stale candidate"):
                    self.owner.adopt("parent", stale, epoch, evaluator)
        evaluator.assert_not_called()
        self.assertEqual(self.owner.active("parent"), active)
        with self.assertRaisesRegex(ValueError, "stale rollback"):
            self.owner.rollback("parent", 0, self.base.identity)
        with self.assertRaisesRegex(ValueError, "outside cell lineage"):
            self.owner.rollback("parent", 1, stale.identity)
        self.assertEqual(self.owner.active("parent"), active)
        self.assertEqual(self.owner.rollback("parent", 1, self.base.identity), 2)
        self.owner.begin("parent", "rolled-back-lease")
        self.assertEqual(self.owner.snapshot("rolled-back-lease")[0]["model"], self.base.identity)
        result = self.advance("accepted-lease", 6, 7)[0]
        self.assertEqual((result["epoch"], result["model"]), (1, first.identity))
        self.assertEqual(self.owner.active("parent")["epoch"], 2)

    def test_failed_independent_evaluation_leaves_no_published_candidate(self):
        self.advance("parent-episode", 0, 5)
        meta, state = self.owner.snapshot("parent-episode")
        candidate, evaluate, _ = self.candidate()

        def failed(old, new):
            result = evaluate(old, new)
            return replace(result, new_loss=result.old_loss + .01)

        with self.assertRaisesRegex(ValueError, "acceptance failed"):
            self.owner.adopt("parent", candidate, 0, failed)
        self.assertEqual(self.owner.active("parent")["epoch"], 0)
        self.assertEqual(self.owner.active("parent")["model"], self.base.identity)
        self.assertEqual(self.owner.snapshot("parent-episode")[0], meta)
        self.assert_state_equal(self.owner.snapshot("parent-episode")[1], state)
        stored = self.owner.db.execute("SELECT id FROM models WHERE id=?", (candidate.identity,)).fetchone()
        self.assertIsNone(stored)

    def test_revocation_stops_old_leases_even_when_cached_and_keeps_others_usable(self):
        self.advance("parent-episode", 0, 5)
        candidate, evaluate, _ = self.candidate()
        self.owner.adopt("parent", candidate, 0, evaluate)
        self.owner.continue_with_active("parent-episode", "edited-lease")
        self.advance("edited-lease", 5, 6)
        self.owner.rollback("parent", 1, self.base.identity)
        self.owner.revoke(candidate.identity)
        with self.assertRaisesRegex(ValueError, "revoked model"):
            self.owner.snapshot("edited-lease")
        # Even replaying a cached successful event cannot revive a revoked lease.
        with self.assertRaisesRegex(ValueError, "revoked model"):
            self.owner.step("edited-lease", 5, self.inputs[5], elapsed=self.elapsed[5])
        with self.assertRaisesRegex(ValueError, "revoked model"):
            self.owner.rollback("parent", 2, candidate.identity)
        self.advance("parent-episode", 5, 6)
        self.owner.begin("parent", "unrevoked-fresh")
        self.advance("unrevoked-fresh", 0, 1)
        self.owner.revoke(self.base.identity)
        with self.assertRaisesRegex(ValueError, "revoked model"):
            self.owner.begin("parent", "must-not-exist")
        with self.assertRaisesRegex(ValueError, "unknown or closed"):
            self.owner.snapshot("must-not-exist")

    def test_finish_blocks_further_events_without_changing_other_episode(self):
        self.advance("parent-episode", 0, 5)
        self.owner.divide("parent-episode", "child", "child-episode", "control")
        _, child_state = self.owner.snapshot("child-episode")
        self.owner.finish("parent-episode")
        with self.assertRaisesRegex(ValueError, "closed episode"):
            self.advance("parent-episode", 5, 6)
        self.assert_state_equal(self.owner.snapshot("child-episode")[1], child_state)
        self.advance("child-episode", 5, 6)


if __name__ == "__main__":
    unittest.main()
