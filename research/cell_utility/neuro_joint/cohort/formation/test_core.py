"""Exhaustive small controls. No use of held-out dialogue material."""
import itertools
import unittest

import numpy as np

from .core import ARMS, POOLS, decompose, design, gather, score_source, select
from .fit import diagnostics
from .scoring import panel_summary


class Core(unittest.TestCase):
    def test_prefix_map(self):
        rng = np.random.default_rng(720)
        p = rng.normal(size=(3, 2, 7))
        seq = [(rng.normal(size=(k, 7)), rng.integers(0, 2, k)) for k in (2, 5, 1, 10)]
        for online in (False, True):
            a, b = np.eye(7), np.arange(7)*.1
            records = design(a, b, seq, online)
            expected = []
            for x, y in seq:
                beta = (b+.5*p) @ np.linalg.inv(a+.5*np.eye(len(b)))
                expected.append(np.clip(beta @ x.T, 0., 1.))
                if online:
                    a = a+x.T @ x/len(y)
                    b = b+x.T @ y/len(y)
            np.testing.assert_allclose(records.predict(p), np.concatenate(expected, axis=2), atol=1e-12)

    def test_current_and_future_labels_hidden(self):
        rng = np.random.default_rng(721)
        seq = [(rng.normal(size=(2, 3)), rng.integers(0, 2, 2)) for _ in range(4)]
        changed = [(x, y if i == 0 else 1-y) for i, (x, y) in enumerate(seq)]
        for online in (False, True):
            def read(rows):
                return design(np.eye(3), np.ones(3), rows, online)
            x, y = read(seq), read(changed)
            np.testing.assert_array_equal(x.operator, y.operator)
            limit = 4 if online else 8
            np.testing.assert_array_equal(x.offset[:limit], y.offset[:limit])

    def test_search_exactly_all_pairs(self):
        rng = np.random.default_rng(722)
        p = rng.random((4, 6, 7))
        y = rng.integers(0, 2, 7)
        w = rng.dirichlet(np.ones(7))
        best, naive, gains = select(p, y, w)
        pairs = np.array(list(itertools.combinations(range(6), 2)))
        scores = np.stack([((p[:, pair].mean(axis=1)-y)**2) @ w for pair in pairs], axis=1)
        np.testing.assert_array_equal(best, pairs[scores.argmin(axis=1)])
        np.testing.assert_allclose(gains, scores.mean(axis=1)-scores.min(axis=1))
        check = ((p-y)**2) @ w
        np.testing.assert_array_equal(naive, np.sort(check.argsort()[:, :2], axis=1))
        tied = select(p*0, y, w)
        np.testing.assert_array_equal(tied[0], np.tile([0, 1], (4, 1)))

    def test_exact_random_and_derangement(self):
        rng = np.random.default_rng(723)
        p, y = rng.random((2, 5, 7)), rng.integers(0, 2, 7)
        edges = np.tile([[0, 2], [2, 3], [1, 4], [1, 2]], (2, 1, 1))
        derangements = [u for u in itertools.permutations(range(4)) if all(i != j for i, j in enumerate(u))]
        random = np.mean([(p[:, pair].mean(axis=1)-y)**2
                          for pair in itertools.combinations(range(5), 2)], axis=0)
        for i in range(4):
            chosen, rand, wrong, flat = decompose(p, y, edges, i)
            np.testing.assert_allclose(rand, random)
            expected = np.mean([(gather(p, edges[:, u[i]])-y)**2 for u in derangements], axis=0)
            np.testing.assert_allclose(wrong, expected)
            np.testing.assert_allclose(chosen, (gather(p, edges[:, i])-y)**2)
            self.assertTrue((rand >= flat).all())

    def test_opposite_orientation(self):
        p = np.zeros((2, 4, 1))
        p[1, 1:] = 1.
        indices = np.tile([[0, 1], [1, 2]], (2, 1, 1))
        seq = [(np.ones((1, 1)), np.zeros(1)) for _ in range(9)]
        z = design(np.zeros((1, 1)), np.zeros(1), seq, False)
        costs, early = score_source(z, p, np.zeros((1, 1)), np.zeros((1, 1)), indices, indices, 0, False)
        for panel in (costs, early):
            np.testing.assert_allclose(panel[:, ARMS.index("pair")], [1., 0.])
            np.testing.assert_allclose(panel[:, ARMS.index("same_half")], [0., 1.])

    def test_endpoint_reduction(self):
        rng = np.random.default_rng(724)
        roster = [dict(service=s, held=21, panel="test", related=False) for s in (1, 0, 1)]
        rows = [{k: (rng.random((4, len(ARMS))), rng.random((4, len(ARMS)))) for k in POOLS}
                for _ in roster]
        p = np.tile([[0, 1], [1, 2], [1, 3]], (4, 1, 1))
        diag = {str(k): diagnostics(p, p, k, np.zeros((4, 3))) for k in POOLS}
        result = panel_summary(rows, roster, "absent", False, diag)
        self.assertEqual(result["sources"], 2)
        for k in POOLS:
            c = result["pools"][str(k)]["contrasts"]["random"]
            self.assertAlmostEqual(c["mean"], (c["forward"]+c["reverse"])/2)
            self.assertEqual(diag[str(k)]["reverse_edge_retained"], 1.)

    def test_complete_synthetic_graph(self):
        import json
        from unittest.mock import patch
        from .fit import train
        from .scoring import replay
        rng = np.random.default_rng(725)
        ids = np.arange(52*16).reshape(1, 52, 16)
        data = {i: (np.r_[rng.normal(size=320), 1.][None], rng.integers(0, 2, 1)) for i in ids.ravel()}
        gram = np.tile(np.eye(321), (4, 1, 1))
        rhs = np.ones((4, 321))
        prefix = [design(gram[i], rhs[i], [data[j] for j in range(i*8, i*8+8)], True) for i in range(4)]
        with patch("neuro_joint.cohort.formation.fit.ROUNDS", 1):
            arrays, audit, clocks = train(ids, data, gram, rhs, prefix)
        rows = [[data[100+11*i+j] for j in range(11)] for i in range(4)]
        roster = [dict(service=i, held=19, panel=["test","dev"][i//2], related=False) for i in range(4)]
        for online in (False, True):
            results, timing = replay(arrays, rows, roster, online)
            summary = panel_summary(results, roster, "absent", online, audit)
            self.assertEqual(summary["held"], 44)
            self.assertEqual(summary["sources"], 4)
            self.assertTrue(json.dumps([audit, clocks, timing, summary], allow_nan=False))
