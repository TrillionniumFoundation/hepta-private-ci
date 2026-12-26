"""Synthetic tests for time boundaries, feature access, source and method interventions."""
import itertools
from types import SimpleNamespace
import unittest

import numpy as np

from ..residual.records import K
from .fit import family, features, method_history
from .scoring import intervene, project, replay


class Models(unittest.TestCase):
    def test_history_not_current(self):
        turns = []
        for service, action in [("x", "find_room"), ("y", "cancel_room"),
                                ("z", "create_car"), ("w", "search_address")]:
            turns += [dict(speaker="USER"), dict(speaker="SYSTEM", frames=[
                      dict(service=service, service_call=dict(method=action))])]
        self.assertEqual(method_history(dict(turns=turns)), [("x", 1), ("y", 3), ("z", 4)])

    def test_information(self):
        rng = np.random.default_rng(811)
        b = SimpleNamespace(x=rng.normal(size=(4, 9)), service=np.array([0, 6, K-1, K]))
        codes = np.array([0, 2, 6, 1])
        self.assertEqual(features(b, codes, "x").shape, (4, 9))
        z = features(b, codes, "m")
        u = features(b, codes, "s")
        np.testing.assert_array_equal(u[:, :16], z)
        np.testing.assert_array_equal(u[:, 16:].sum(axis=1), [1., 1., 1., 0.])

    def test_exact_permutation(self):
        rng = np.random.default_rng(812)
        service = np.array([0, 2, 2, 1, 2, 1, K, 0])
        stage = np.array([0, 0, 0, 0, 0, 1, 1, -1])
        code = np.array([1, 1, 1, 3, 3, 3, 3, 3])
        raw = rng.random((len(service), K+1))
        cost, same = intervene(raw, service, stage, code)
        for indices in ([0, 1, 2], [3, 4], [5]):
            perms = list(itertools.permutations(indices))
            exact = np.mean([raw[indices, service[list(p)]] for p in perms], axis=0)
            np.testing.assert_allclose(cost[indices], exact)
            np.testing.assert_allclose(same[indices], np.mean(
                [service[indices] == service[list(p)] for p in perms], axis=0))
        np.testing.assert_array_equal(cost[-2:], [raw[-2, K], raw[-1, 0]])

    def test_phase_training_no_cross(self):
        rng = np.random.default_rng(813)
        x = rng.normal(size=(40, 7))
        s = np.arange(40) % 4
        y = rng.random(40)
        phase = np.repeat([-1, 0, 1], [10, 15, 15])
        def train(a):
            return family(x, a, a-.3, np.ones(40), s, s, phase, True)
        model = train(y)
        out, direct, old = project(x, phase, np.full(40, .3), model)
        np.testing.assert_allclose(out[:10, :K+1], old[:10])
        np.testing.assert_allclose(direct[10:25], np.clip(x[10:25] @ model[1, K+1], 0, 1))
        y[phase == 1] += 1.
        other = train(y)
        np.testing.assert_array_equal(model[1], other[1])
        np.testing.assert_array_equal(model[:, K-1], model[:, K])

    def test_predictions_with_new_labels(self):
        rng = np.random.default_rng(814)
        n, d = 36, 5
        b = SimpleNamespace(x=rng.normal(size=(n, d)), real=rng.integers(0, 2, n).astype(float),
                            service=np.repeat(np.arange(6), 6), phase=np.tile([-1, -1, 0, 0, 1, 1], 6),
                            reset=np.arange(n)%6 == 0)
        codes = np.arange(n)%7
        model = dict(router=rng.normal(size=(d, K)), global_head=rng.normal(size=d))
        for k in ("x", "m", "s"):
            model[k] = family(features(b, codes, k), b.real, b.real-.3, np.ones(n),
                              b.service, codes, b.phase, k != "x")
        first, _ = replay(b, codes, model)
        b.real[3:6] = 1-b.real[3:6]
        second, _ = replay(b, codes, model)
        check = (np.arange(n) < 3) | (np.arange(n) >= 6)
        for k in first:
            np.testing.assert_array_equal(first[k][check], second[k][check])
