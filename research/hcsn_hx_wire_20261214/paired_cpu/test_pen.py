"""Protocol checks. Generated arrays only, no network or source files."""
import unittest

import numpy as np
import pen
import duration


class Protocol(unittest.TestCase):
    def test_lut_and_gradients(self):
        x = np.random.default_rng(81).normal(size=(11, pen.STEPS, 2))
        g = np.random.default_rng(82).normal(size=(11, pen.D))
        for mode in ("hx", "linear", "leak", "no_call", "no_panic"):
            net = pen.Tower(mode, 2, 29)
            pred = net.forward(x)
            grads = net.backward(g)
            ref, _, expected, _ = pen.flow.run(mode, net.p, x, g)
            np.testing.assert_allclose(pred, ref, atol=2e-12, rtol=0)
            for name in grads:
                np.testing.assert_allclose(grads[name], expected[name], atol=2e-11, rtol=0)

    def test_contrastive_vjp(self):
        rng = np.random.default_rng(123)
        x, y, dx, dy = rng.normal(size=(4, 18, 8))
        _, (gx, gy) = pen.contrastive(x, y)
        h = 1e-6
        f = lambda t: pen.contrastive(x + t*dx, y + t*dy)[0]
        self.assertAlmostEqual((f(h) - f(-h))/(2*h), (dx*gx + dy*gy).sum(), places=7)

    def test_joint_hx_bp(self):
        rng = np.random.default_rng(144)
        samples = [rng.normal(size=(9, pen.STEPS, j)) for j in (2, 1)]
        nets = pen.towers("hx", 42)
        def objective():
            return pen.contrastive(*(net.forward(x) for x, net in zip(samples, nets)))
        _, g = objective()
        grads = [net.backward(a) for net, a in zip(nets, g)]
        directions = [{k: rng.normal(size=v.shape) for k, v in t.p.items()} for t in nets]
        exact = sum((dg[k]*vec[k]).sum() for dg, vec in zip(grads, directions) for k in dg)
        def shift(amount):
            for net, vec in zip(nets, directions):
                for k, v in vec.items():
                    net.p[k] += amount*v
        h = 1e-6
        shift(h)
        plus = objective()[0]
        shift(-2*h)
        minus = objective()[0]
        np.testing.assert_allclose((plus-minus)/(2*h), exact, rtol=1e-6, atol=1e-6)

    def test_cca_optimality(self):
        rng = np.random.default_rng(92)
        x, y = rng.normal(size=(200, 20)), rng.normal(size=(200, 13))
        heads, opt = pen.maps(x, y)
        outputs = []
        for a, (w, b) in zip((x, y), heads):
            proj = a @ w + b
            scaled = w * (a.std(0) + 1e-6)[:, None]
            np.testing.assert_allclose(proj.mean(0), 0, atol=1e-12)
            np.testing.assert_allclose(proj.T @ proj / len(x) + .1*scaled.T @ scaled,
                                       np.eye(pen.D), atol=2e-12)
            outputs.append(proj)
        cross = outputs[0].T @ outputs[1] / len(x)
        np.testing.assert_allclose(cross, np.diag(np.diag(cross)), atol=2e-12)
        self.assertAlmostEqual(cross.trace()/pen.D, opt, places=12)

    def test_views_and_splits(self):
        x = np.arange(1, 86)[None, :]
        norm = pen.normalized_time(x)
        np.testing.assert_allclose(norm, pen.normalized_time(np.pad(x, ((0,0), (16, 4)))))
        self.assertAlmostEqual(float(norm.mean()), float(x.mean()))
        groups = np.repeat([0, 1, 2], [20, 20, 10])
        idx = pen.derange(groups, 11)
        np.testing.assert_array_equal(groups[idx], groups)
        np.testing.assert_array_equal(np.sort(idx), np.arange(len(groups)))
        self.assertTrue(np.all(idx != np.arange(len(idx))))
        ties = pen.evaluate(np.zeros((50, 2)), np.zeros((50, 2)), groups)
        np.testing.assert_allclose(ties.mean(0), np.tile([1, 5, 10], 4) * np.repeat([1, 1, 3, 3], 3)/50)
        eye = np.eye(50)
        np.testing.assert_array_equal(pen.evaluate(eye, eye, groups), np.ones((50, 12)))

    def test_bidirectional_permutation_null(self):
        # Exhaustively average over all assignments in one tied group. This
        # independently checks the two-way trace and null variance formula.
        from itertools import permutations
        scores = np.array([[2,2,0,1], [0,1,2,3], [2,3,3,1], [4,3,2,1.]])
        block = .5 * (duration.winner(scores)+duration.winner(scores.T).T)
        all_totals = []
        for p in permutations(range(4)):
            mat = scores[:, p]
            total = pen.topk(mat)[:,0].sum()/2 + pen.topk(mat.T)[:,0].sum()/2
            self.assertAlmostEqual(total, block[np.arange(4), p].sum())
            all_totals.append(total)
        h = np.eye(4) - .25
        self.assertAlmostEqual(np.mean(all_totals), 1.)
        self.assertAlmostEqual(np.var(all_totals), ((h @ block @ h)**2).sum()/3)

    def test_parameter_match(self):
        counts = [sum(v.size for net in pen.towers(mode, 41) for v in net.p.values()) for mode in pen.BP]
        self.assertEqual(set(counts), {1384})


if __name__ == "__main__":
    with pen.threadpool_limits(limits=1):
        unittest.main()
