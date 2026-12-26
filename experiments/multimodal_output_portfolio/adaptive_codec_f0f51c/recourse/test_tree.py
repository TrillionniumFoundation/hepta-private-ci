import unittest

import numpy as np
import torch
from blend_rule import sample_weights

import policy_tree as pt
import recursive_value as rv


def sandbox(seed=377):
    r = np.random.default_rng(seed)
    n = 96
    law = rv.Law(r.integers(0, 12, n), np.arange(n) % 4, r.integers(0, 4, n))
    return law, r.uniform(-0.06, 0.24, (n, len(pt.MENU)))


def independent(law, u, plan, chi, tau):
    prob = u.new_tensor(sample_weights(law.actor))
    value = u.new_zeros(())
    for b in range(4):
        rows = np.where(law.b == b)[0]
        prob_b = prob[rows].sum()
        h = u.new_zeros(())
        for z in range(4):
            c = plan[b]
            cost = 0
            while c.tails:
                i = int(c.read and bool(c.step & z))
                cost += int(c.read)
                c = c.tails[i]
            mass = prob[rows] * (u.new_tensor(law.z[rows] == z) + tau / 4) / (1 + tau)
            if mass.sum().item() == 0:
                continue
            q = torch.dot(mass, u[rows, c.step]) / mass.sum()
            h = h + mass.sum() * (q - chi * q * q - cost * pt.PRICE) / prob_b
        value = value + prob_b * (h - chi * h.square())
    return value


class CausalTree(unittest.TestCase):
    def test_scope_and_budget(self):
        self.assertEqual(len(set(pt.MENU)), 99)
        self.assertEqual([len(pt.AT[p]) for p in pt.PATHS], [1, 16, 16, 33, 33])
        for option in pt.MENU:
            self.assertLessEqual(option.cost, 8)
            self.assertEqual(
                option.cost, 2 * sum(option.path) + sum(i != 0 for i in option.source)
            )
            for k in option.source:
                self.assertEqual(pt.PATHS[k], option.path[: len(pt.PATHS[k])])
        invalid = (
            pt.Tree(-1),
            pt.Tree(int(pt.AT[(1,)][1])),
            pt.Tree(0, True),
            pt.Tree(2, True, (pt.Tree(1),)),
            pt.Tree(3, False, (pt.Tree(3),)),
            pt.Tree(1, False, (pt.Tree(1, False, (pt.Tree(3),)),)),
        )
        for d in invalid:
            with self.assertRaises(ValueError):
                d.validate()

    def test_conditional_stop(self):
        # If the first evidence has its low value, do not buy the second signal.
        for g in (1, 2):
            i = int(pt.AT[(g,)][1])
            j, k = (int(a) for a in pt.AT[(g, 3 - g)][1:3])
            table = np.zeros((4, 99))
            for z in range(4):
                best = i if not z & g else (k if z & (3 - g) else j)
                table[z, best] = 0.04
            prob = np.full(4, 0.25)
            v, tree = pt.optimize(table, prob)
            self.assertEqual(tree.step, g)
            self.assertTrue(tree.read)
            self.assertAlmostEqual(v, 0.16 - 1.5 * pt.PRICE, 12)
            self.assertGreater(v, pt.optimize(table, prob, "commit")[0] + 0.07)
            self.assertEqual(tree, pt.recover(tree.record()))
            trace = []

            def buy(channel, read, audit=trace):
                audit.append((channel, read))
                return 0

            self.assertEqual(tree.run(buy), (i, 1))
            self.assertEqual(trace, [(g, True)])
            with self.assertRaises(ValueError):
                tree.run(lambda g, r: None)

    def test_declined_signal(self):
        i = int(pt.AT[(2, 1)][5])
        table = np.zeros((4, 99))
        table[:, i] = 0.04
        _, tree = pt.optimize(table, np.full(4, 0.25))
        self.assertEqual(tree.run(lambda g, r: None), (i, 0))
        with self.assertRaises(ValueError):
            tree.run(lambda g, r: 1)
        table.fill(0.0)
        _, tree = pt.optimize(table, np.full(4, 0.25))
        self.assertEqual(tree.run(lambda g, r: self.fail("early data")), (0, 0))

    def test_physical(self):
        rng = np.random.default_rng(70)
        panel = {
            "actor": np.arange(20),
            "frames": rng.integers(0, 256, (20, 21, 32, 32, 3), dtype=np.uint8),
            "wav": rng.integers(-200, 200, (20, 21, 800), dtype=np.int16),
        }
        cut = rv.thresholds(panel)
        actual = rv.history(panel, cut)
        before = rv.physical(panel)
        panel["frames"][:, 16:] = 0
        panel["wav"][:, 16:] = 0
        np.testing.assert_array_equal(before, rv.physical(panel))
        panel["wav"][:, 12:16] = 0
        np.testing.assert_array_equal(before[:, [0, 2]], rv.physical(panel)[:, [0, 2]])
        panel["frames"][:, 12:16] = 0
        np.testing.assert_array_equal(actual.b, rv.history(panel, cut).b)
        with self.assertRaises(ValueError):
            rv.movement(panel["frames"][:, :13])

    def test_gradient(self):
        law, x = sandbox()
        for tau in (0.0, 0.125, 8.0):
            tab = rv.estimate(law, x, tau)
            for chi in (0.0, 1.0):
                for mode in pt.READS:
                    value, plan = rv.solve(tab, mode, chi)
                    val, adj = rv.adjoint(law, tab, plan, chi, tau)
                    self.assertEqual(value, val)
                    u = torch.tensor(x, requires_grad=True)
                    independent_value = independent(law, u, plan, chi, tau)
                    self.assertAlmostEqual(value, independent_value.item(), 14)
                    derivative = torch.autograd.grad(independent_value, u)[0]
                    np.testing.assert_allclose(
                        derivative.numpy(), adj, rtol=1e-13, atol=2e-16
                    )
                    self.assertLessEqual(np.max(np.count_nonzero(adj, axis=1)), 4)

    def test_missing_cell(self):
        law, x = sandbox()
        sparse = rv.Law(law.actor, law.b, np.zeros_like(law.z))
        tr = rv.estimate(sparse, x, 0.0)
        _, plan = rv.solve(tr)
        rep, _, bits = rv.trace(sparse, x, plan)
        self.assertEqual(rep["empty"], 12)
        self.assertEqual(bits.sum(), 0)
        with self.assertRaises(ValueError):
            rv.solve(rv.estimate(rv.Law(law.actor, law.b % 2, law.z), x))
        with self.assertRaises(AssertionError):
            rv.adjoint(sparse, tr, plan)


if __name__ == "__main__":
    unittest.main()
