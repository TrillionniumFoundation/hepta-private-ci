"""Small in-memory audits of causal order, sufficient statistics and frozen interventions."""
from copy import deepcopy
from itertools import permutations
import unittest

import numpy as np

from .fit import cost
from .model import (ARMS, DEPTH, NODES, RANDOM, actions, adapted, build, decide, energy,
                    final_heads, grouping, moments, reassignment, sequence)
from .panels import ORDERS, batches, project
from .scoring import assess, compare


def toy(n, seed, d=6):
    rnd = np.random.default_rng(seed)
    rows = []
    for j in range(n):
        a = (j % 5)+1
        rows.append((np.c_[rnd.normal(size=(a, d-1)), np.ones(a)],
                     rnd.integers(0, 2, size=(a, 5)).astype(float)))
    return rows


class Protocol(unittest.TestCase):
    def test_act_alignment(self):
        def ask():
            return dict(speaker="USER", utterance="query")
        def respond(acts, call=False):
            f = dict(service="A", actions=[dict(act=a) for a in acts])
            if call:
                f["service_call"] = dict(method="Find")
            return dict(speaker="SYSTEM", frames=[f])
        row = dict(turns=[ask(), respond(["OFFER"], True), ask(), respond(["INFORM", "REQUEST"]),
                          ask(), respond(["CONFIRM", "CONFIRM"], True)])
        x, y = project(row)
        np.testing.assert_equal(y, [[1, 0, 1, 0, 0], [0, 0, 0, 1, 1]])
        after = deepcopy(row)
        after["turns"][3] = respond(["OFFER"], True)
        after["turns"][4]["utterance"] = "changed"
        after["turns"][5] = respond([])
        z, changed = project(after)
        np.testing.assert_equal(x[0], z[0])
        self.assertFalse(np.array_equal(y[0], changed[0]))

    def test_exact_marginal(self):
        m = toy(8, 1)
        state = moments(m)
        coef = np.random.default_rng(5).normal(size=(3, 6, 5))
        # Verify both the absolute unbounded risk and the cross-term gain identity.
        raw = np.sum([np.mean((x @ coef[..., :4]-y[:, :4])**2, axis=(1, 2)) for x, y in m], axis=0)
        np.testing.assert_allclose(raw, energy(state, coef), atol=1e-12)
        g, b, _ = state
        h = coef[0, :, :4]
        for j in (1, 2):
            delta = coef[j, :, :4]-h
            gain = (delta*(2*(b[:, :4]-g@h)-g@delta)).sum()/4
            self.assertAlmostEqual(gain, raw[0]-raw[j])
        direct = adapted(g, b, coef, 4.)
        for u, v in zip(direct, coef, strict=True):
            np.testing.assert_allclose((g+4*np.eye(6)) @ u, b+4*v, atol=1e-12)

    def test_groups(self):
        p = np.zeros((26, 4))
        for perm in (None, np.arange(26)[::-1]):
            nodes = grouping(p, perm)
            self.assertEqual([len(v) for v in nodes[-8:]], [3, 3, 3, 4, 3, 3, 3, 4])
            for j in range(NODES//2):
                a, b = nodes[2*j+1:2*j+3]
                self.assertEqual(sorted([*a, *b]), sorted(nodes[j]))

    def test_old_target_irrelevant(self):
        g = [toy(42, i) for i in range(26)]
        h = deepcopy(g)
        for rows in h:
            for _, y in rows:
                y[:, -1] = 1.-y[:, -1]
        a, p, _ = build(g)
        b, q, _ = build(h)
        np.testing.assert_equal(p, q)
        np.testing.assert_allclose(a[..., :4], b[..., :4], atol=1e-12)
        self.assertGreater(abs(a[..., 4]-b[..., 4]).max(), .01)
        for v, w in zip(sequence(g[0], batches(0, 1)[0], a), sequence(h[0], batches(0, 1)[0], b),
                        strict=True):
            np.testing.assert_allclose(v, w, atol=1e-12)

    def test_future_labels_and_features(self):
        models = np.random.default_rng(2).normal(size=(3, 15, 6, 5))
        rows = toy(24, 2)
        order = batches(1, 4)[2]
        path, loss = sequence(rows, order, models)
        for cutoff in range(1, 6):
            changed = deepcopy(rows)
            for k in order[cutoff:].ravel():
                changed[k][1][:] = 1.-changed[k][1]
                changed[k][0][:] += 30.
            p, z = sequence(changed, order, models)
            np.testing.assert_equal(loss[:cutoff], z[:cutoff])
            np.testing.assert_equal(path[:cutoff+1], p[:cutoff+1])
            p2, z2 = sequence(rows, order[:cutoff], models)
            np.testing.assert_equal(path[:cutoff+1], p2)
            np.testing.assert_equal(loss[:cutoff], z2)

    def test_growth_prune_turn(self):
        z = np.ones((4, 1, 15))*.8
        z[0, 0, 1] = 0.
        z[0, 0, 0] = .2
        z[1, 0, 0] = 0.
        z[1, 0, 2] = 0.
        z[2:, 0, 2] = 0.
        path = decide(z)
        np.testing.assert_equal(path[:, 0], [0, 1, 0, 2, 2])
        a = actions(z, path)
        self.assertEqual(a["prune"].sum(), 1)
        self.assertEqual(a["turn"].sum(), 1)
        self.assertTrue(np.all(path[1:, -2] == 1))
        self.assertTrue((np.diff(DEPTH[path[:, 0]]) <= 1).all())

    def test_degree_preserving(self):
        h = np.array([0, 1, 2, 1, 3, 4])
        freq = reassignment(h)
        costs = np.arange(6*NODES).reshape(6, NODES)**2
        actual = np.sum(costs*freq, axis=1)
        legal = [r for r in permutations(h) if np.array_equal(DEPTH[list(r)], DEPTH[h])]
        expected = np.mean([costs[np.arange(len(h)), r] for r in legal], axis=0)
        np.testing.assert_allclose(actual, expected)
        for v in legal:
            self.assertEqual(sorted(v), sorted(h))

    def test_aggregation(self):
        rows = toy(6, 3)
        models = np.random.default_rng(1).normal(size=(1+RANDOM, NODES, 6, 5))
        heads, local = final_heads(rows, models)
        bank = np.concatenate([heads.reshape(-1, 6, 5), local[None], models[0, :1]])
        loss, steps, _ = assess(rows, bank)
        self.assertEqual(steps, sum(len(x) for x, _ in rows))
        ref = np.mean([np.mean((np.clip(x@bank, 0., 1.)-y)**2, axis=1) for x, y in rows], axis=0)
        np.testing.assert_allclose(loss, ref, atol=1e-14)
        p = np.random.default_rng(4).integers(NODES, size=(3, ORDERS, 7, 3+RANDOM))
        perm = np.stack([reassignment(i) for i in p[:, :, -1, 0].T])
        cum = compare(np.array([loss]*3), p, perm)
        for i, v in enumerate(p):
            for j, w in enumerate(v[:, -1]):
                values = [loss[w[k]] for k in (0, -2, -1)]
                values.append(perm[j, i] @ loss[:NODES])
                values.append(np.mean([loss[k*NODES+t] for k, t in enumerate(w[1:-2], 1)], axis=0))
                values.extend([loss[0], loss[-2], loss[-1]])
                self.assertEqual(len(values), len(ARMS))
                np.testing.assert_allclose(values, cum[i, j])

    def test_bytes(self):
        a, b = cost(4, 22), cost(5, 22)
        for q in (a, b):
            self.assertEqual(q["bank_down"], q["root_down"]*15)
            self.assertLess(q["distributed_root"], q["central"])
            self.assertGreater(q["distributed"], q["central"])
        self.assertEqual(b["per_stat"]-a["per_stat"], 321*8)
