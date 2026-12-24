import unittest

import numpy as np

import hybrid as h
from . import class_stream as s, study_stream as trial


class ClassStreamTests(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(725)
        self.chunks = []
        for ids in (np.arange(60), *(np.arange(i, i+10) for i in range(60, 120, 10))):
            y = np.repeat(ids, 6)
            x = h.augment(rng.normal(size=(len(y), 9)))
            self.chunks.append((x, y))
        self.test = h.augment(rng.normal(size=(120, 9))), np.arange(120)

    def test_equivalent_to_refit_after_each_batch_and_deletion(self):
        trials = trial.exact(self.chunks, self.test)
        for name in ("rls", "info"):
            self.assertEqual(len(trials[name]), 8)
            self.assertTrue(trials[name][-1]["rejected_repeat"])
            for step in trials[name]:
                self.assertEqual(step["mismatched"], 0)
                self.assertLess(step["score_max_abs"], 1e-11)
            self.assertNotIn("2", trials[name][-1]["groups"])
            self.assertEqual(trials[name][-1]["accesses"], 0)

    def test_ledger_version_and_deleted_items_fail_closed(self):
        for method in ("info", "rls"):
            state = s.Growing(10, method)
            state.extend(*self.chunks[0], 0)
            state.extend(*self.chunks[1], 1)
            original = state.w.copy()
            with self.assertRaises(ValueError):
                state.revoke(0, state.version)
            with self.assertRaises(ValueError):
                state.revoke(1, state.version-1)
            state.ledger[1][2][0, 0] += .01
            with self.assertRaises(ArithmeticError):
                state.revoke(1, state.version)
            np.testing.assert_array_equal(original, state.w)
            state.ledger[1][2][0, 0] -= .01
            state.revoke(1, state.version)
            with self.assertRaises(ValueError):
                state.extend(*self.chunks[1], 1)

    def test_exact_single_row_and_dual(self):
        x, y = self.chunks[0]
        for n in (1, 4, 32):
            counter = s.cold(x[:n], np.eye(120)[y[:n]], repeats=3)
            self.assertEqual("one_gradient" in counter["median_us"], n == 1)
            self.assertLess(max(counter["max_error"].values()), 1e-8)

    def test_replay_and_new_match_initial_bp_and_cumulative_exposure(self):
        trials = trial.train_bp(self.chunks, self.test, 29)
        for name in s.ADAM:
            seq = trials[name]
            self.assertEqual(seq[0]["groups"], trials["refit"][0]["groups"])
            self.assertEqual(len(seq), 8 if name == "refit" else 7)
            if name != "refit":
                for i in range(7):
                    self.assertEqual(sum(step["accesses"] for step in seq[:i+1]),
                                     trials["refit"][i]["accesses"])
        self.assertEqual(trials["replay"][-1]["arrays"]["replay"], 120*5*(10+1)*8)
        self.assertEqual(trials["new"][-1]["arrays"]["replay"], 0)
        self.assertNotIn("2", trials["refit"][-1]["groups"])

    def test_schedule_is_domain_balanced(self):
        labels = {f"{i}-{j}": i for i in range(10) for j in range(15)}
        held = {f"{i}-{j}" for i in range(10) for j in range(3)}
        groups = trial.cohorts(labels, held)
        self.assertEqual(set(sum(groups, [])), set(labels)-held)
        for j, tasks in enumerate(groups):
            np.testing.assert_array_equal(np.bincount([labels[v] for v in tasks]), [6 if not j else 1]*10)

    def test_retention_alone_does_not_pass(self):
        s1 = dict(retained=.9, novel=.1, final=.5)
        s2 = dict(retained=.7, novel=.3, final=.5)
        self.assertFalse(trial.decision(dict(info=s1, replay=s2))["passed"])
        self.assertTrue(trial.decision(dict(info=s1, replay=s1))["passed"])

    def test_exact_history_can_forget_every_old_row(self):
        # With identical observable inputs the more frequent class wins,
        # regardless of whether its rows or only sufficient statistics remain.
        for mode in ("info", "rls"):
            state = s.Growing(1, mode)
            state.extend(np.ones((2, 1)), np.zeros(2, dtype=int), 0)
            self.assertEqual(int(state.w.argmax()), 0)
            state.extend(np.ones((3, 1)), np.ones(3, dtype=int), 1)
            np.testing.assert_allclose(state.w, [[2./6., 3./6.]])
            self.assertEqual(int(state.w.argmax()), 1)
            state.revoke(1, state.version)
            np.testing.assert_allclose(state.w, [[2./3.]])
