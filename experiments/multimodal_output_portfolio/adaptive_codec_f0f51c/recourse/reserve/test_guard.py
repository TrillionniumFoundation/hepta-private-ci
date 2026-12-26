import unittest

import numpy as np
import torch
from adjoint import forward_table
from generator import Generator, ancestors
from recursive_value import branch, estimate
from test_generator import fixture
from trained import Reduced

import guard as gd


class ReserveTest(unittest.TestCase):
    def test_gradient(self):
        _, _, law = fixture(27)
        rng = np.random.default_rng(99127)
        u = rng.uniform(-0.03, 0.21, (len(law.actor), 99))
        for p in (0.0, 0.25, 0.75, 1.0):
            v, w, policy = gd.mix(law, u, p)
            z = rng.normal(size=u.shape)
            h = 1e-6
            direct = [gd.mix(law, u + sign * h * z, p, policy)[0] for sign in (1, -1)]
            self.assertLess(
                abs((direct[0] - direct[1]) / (2 * h) - (w * z).sum()), 1e-9
            )
            self.assertLess(abs(v - (direct[0] + direct[1]) / 2), 2e-9)
            self.assertTrue((w >= 0).all())
            if p == 1:
                self.assertEqual(np.count_nonzero(w[:, 1:]), 0)

    def test_projection(self):
        g = torch.Generator().manual_seed(9125)
        a = torch.randn(55, dtype=torch.float64, generator=g)
        for b in (
            a,
            -a,
            torch.zeros_like(a),
            torch.randn(55, dtype=a.dtype, generator=g),
        ):
            v, t = gd.project(a, b)
            self.assertGreaterEqual(t, 0)
            self.assertGreaterEqual(float(v @ a), -1e-13)
            self.assertGreaterEqual(float(v @ b), -1e-13)
            torch.testing.assert_close(v, a + t * b)
            self.assertAlmostEqual(float(t * (v @ b)), 0.0)

    def test_reject(self):
        _, x, law = fixture(17)
        model = Generator("direct", 71)
        u, _ = forward_table(model, x)
        _, w, policy = gd.mix(law, u, 0)
        old = [p.detach().clone() for p in model.parameters()]
        with torch.no_grad():
            model.text.bias.add_(1)
        scale, checks = gd.protect(model, x, law, old, policy, 1, 1, w)
        self.assertEqual(scale, 0.0)
        self.assertEqual(len(checks), 5)
        for a, b in zip(old, model.parameters(), strict=True):
            torch.testing.assert_close(a, b, atol=0, rtol=0)

    def test_restricted(self):
        _, x, law = fixture(31)
        model = Reduced(Generator("hepta", 131))
        u, _ = forward_table(model, x)
        v, w, plan = gd.mix(law, u, 0)
        local = gd.restricted(model, x, ancestors(w))
        np.testing.assert_allclose(local[w != 0], u[w != 0], atol=1e-14, rtol=0)
        np.testing.assert_allclose(local[:, 0], u[:, 0], atol=1e-14, rtol=0)
        self.assertLess(abs(branch(estimate(law, local), plan)[0] - v), 1e-14)

    def test_updates(self):
        _, x, law = fixture(21)
        for kind in ("hepta", "direct"):
            for arm in gd.METHODS:
                net = Generator(kind, 17)
                result = gd.learn(
                    Reduced(net) if kind == "hepta" else net, x, law, arm, 2
                )
                r = result["history"]
                self.assertEqual(len(r), 3)
                exact, _ = forward_table(net, x)
                for p, k in [(0, "online"), (1, "offline"), (0.25, "stress")]:
                    self.assertAlmostEqual(gd.mix(law, exact, p)[0], r[-1][k], 12)


if __name__ == "__main__":
    unittest.main()
