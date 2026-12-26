"""Synthetic chronology, fold, weighting, correction and control checks."""
from types import SimpleNamespace
import unittest

import numpy as np

from .fit import cross
from .records import K, adjust, age, extract, previous, targets
from .scoring import forecast, risks, routing, weights


class TestResidual(unittest.TestCase):
    def test_order(self):
        row = {"turns": []}
        for call in ("a", None, "a", None, None, "b", None, "b", None):
            row["turns"].append(dict(speaker="USER", utterance="yes"))
            frames = [] if call is None else [dict(service=call, service_call=dict(method="find"))]
            row["turns"].append(dict(speaker="SYSTEM", frames=frames))
        _, x, y, known, phase = extract(row)
        self.assertEqual(x.shape, (8, 321))
        self.assertEqual(known, ["a"]*5+["b"]*3)
        self.assertEqual(phase, [-1]*4+[0, 1, 1, 0])
        self.assertEqual(y.tolist(), [0., 1., 0., 0., 1., 0., 1., 0.])

    def test_boundaries(self):
        a = np.arange(12.).reshape(6, 2)
        starts = np.array([True, False, False, True, True, False])
        np.testing.assert_array_equal(age(starts), [0, 1, 2, 0, 0, 1])
        np.testing.assert_array_equal(previous(a, starts), [[0, 0], [0, 1], [2, 4], [0, 0], [0, 0], [8, 9]])
        b = np.full((6, 2), .25)
        self.assertAlmostEqual(adjust(b, b+1., starts)[2, 0], .45)

    def test_current_and_other_dialogue_outcomes(self):
        rng = np.random.default_rng(77)
        x = rng.normal(size=(12, 9))
        service = np.repeat([0, 1, 2], 4)
        batch = SimpleNamespace(x=x, first=np.arange(12)%6 == 0,
                                reset=(np.arange(12)%6 == 0) | (np.arange(12)%4 == 0),
                                service=service, real=np.zeros(12))
        model = dict(global_head=rng.normal(size=(9, 3))*.2, router=rng.normal(size=(9, K)),
                     full=rng.normal(size=(K+1, 9, 3))*.1, levels=np.full(K, .2),
                     small=rng.normal(size=(3, K+1, 2))*.2)
        a = forecast(batch, model, "test")["actual"]
        batch.real[2:6] = 1.
        b = forecast(batch, model, "test")["actual"]
        np.testing.assert_array_equal(a["real"][:2], b["real"][:2])
        np.testing.assert_array_equal(a["real"][6:], b["real"][6:])
        np.testing.assert_array_equal(a["match"][:3], b["match"][:3])
        logits = np.zeros((3, 2))
        evidence = np.array([[0., .2], [.5, 0.], [0., 1.]])
        np.testing.assert_array_equal(routing(logits, evidence, [True, False, True]), [0, 1, 0])

    def test_crossfit(self):
        rng = np.random.default_rng(78)
        x, y = rng.normal(size=(50, 6)), rng.random((50, 3))
        fold = np.repeat(np.arange(5), 10)
        a = cross(x, y, np.ones(50), fold)
        y[:10] = 1-y[:10]
        b = cross(x, y, np.ones(50), fold)
        np.testing.assert_array_equal(a[:10], b[:10])

    def test_balanced_dialogues(self):
        group = np.r_[np.repeat(0, 5), np.arange(1, 20), np.arange(19)]
        service = np.r_[np.zeros(24, int), np.ones(19, int)]
        batch = SimpleNamespace(service=service, group=group, keys=list(range(20)))
        ids, _, w, a = weights(batch, np.ones(len(group), bool))
        self.assertEqual((len(ids), a["sources"], a["discarded"]), (24, 1, 1))
        self.assertAlmostEqual(w[:5].sum(), 1/20)
        self.assertAlmostEqual(w[5], 1/20)

    def test_conditional_loss(self):
        q = np.array([.03, .5, .93])
        mu = np.array([.2, .5, .8])
        np.testing.assert_allclose(risks(q, mu), mu*(1-q)**2+(1-mu)*q**2)
        a = SimpleNamespace(real=np.ones(3), service=np.array([0, 1, K]))
        _, truth = targets(a, np.r_[.2, .8, np.full(K-2, .2)], "dev")
        np.testing.assert_array_equal(truth[:, 1], [.2, .8, .5])
        np.testing.assert_array_equal(truth[:, 2], .5)
