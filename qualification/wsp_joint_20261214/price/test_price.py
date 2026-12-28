"""Public algebra checks run without model files. Set PRICE_INPUT for read-only archive checks."""
import os
import unittest
from pathlib import Path
from types import SimpleNamespace

import run
from fast import response
from fit import Ball, Space
from price import Archive, Pairs, gelu, refined_bound
import numpy as np
from numpy.linalg import norm
from scipy.special import log_softmax


def graph():
    rng = np.random.default_rng(8363)
    a = SimpleNamespace()
    a.day = np.repeat(np.arange(4), 13)
    a.days = np.unique(a.day)
    a.y = rng.integers(0, 7, len(a.day))
    a.y[-1] = -1
    a.r1 = .04
    a.r3 = .007
    a.w = rng.normal(size=768)/80
    a.Z = rng.normal(size=(len(a.day), 7, 768))*.4
    a.S = rng.normal(size=(len(a.day), 7, 4))
    a.H = rng.normal(size=a.Z.shape)
    a.H[:, :, :4] = gelu(a.S)
    a.zp = a.H @ a.w
    a.B1 = rng.normal(size=(4, 2))*.05
    a.P = rng.normal(size=(4, 768))*.00005
    a.p = rng.normal(size=768)*.00005
    a.L = a.B1 @ (rng.normal(size=(2, 768))*.0001)
    a.l = a.p + rng.normal(size=768)*.00005
    a.Hcur = a.H.copy()
    a.Hcur[:, :, :4] = gelu(a.S + a.Z @ (a.L - a.P).T)
    a.z0 = a.Hcur @ (a.w + a.l - a.p)
    return a


class PublicChecks(unittest.TestCase):
    def test_pair_invariants(self):
        a = graph()
        rng = np.random.default_rng(9)
        p = Pairs(a.day, a.y)
        c = rng.normal(size=(4, 7))[a.day] + rng.normal(size=(len(a.day), 1))
        np.testing.assert_allclose(p.margin(a.z0+c), p.margin(a.z0), atol=1e-14)
        self.assertAlmostEqual(p.loss(c), np.log(2))
        u = rng.normal(size=len(p.i))
        self.assertAlmostEqual(p.margin(a.z0)@u, np.sum(a.z0*p.transpose(u)))

    def test_ball(self):
        x = np.eye(4)
        v = np.arange(4.)
        np.testing.assert_allclose(Ball(x).solve(v, 1.), v/norm(v))
        np.testing.assert_allclose(Ball(x).solve(v, 5.), v)
        x[:, -1] = 0.
        self.assertEqual(Ball(x).solve(v, 5.)[-1], 0.)

    def test_sensitivity_and_fit(self):
        a = graph()
        rng = np.random.default_rng(123)
        for name in ("row64", "row768", "joint16", "joint1536"):
            sp = Space(a, name, 1)
            u = sp.at + rng.normal(size=sp.at.shape)*.0001
            v = sp.bt + rng.normal(size=sp.bt.shape)*.00001
            du, dv = rng.normal(size=u.shape), rng.normal(size=v.shape)
            d1, d3 = sp.expand(u, v)
            hidden = a.H.copy()
            hidden[:, :, :4] = gelu(a.S + a.Z @ d1.T)
            expected = hidden @ (a.w + d3)
            np.testing.assert_allclose(sp.forward(u, v)[0], expected[a.day<2], atol=1e-12)
            for kind in ("square", "ce", "pair"):
                def f(h):
                    z, _ = sp.forward(u+h*du, v+h*dv)
                    if kind == "ce":
                        return -log_softmax(z, axis=1)[np.arange(len(z)), sp.y].mean()
                    if kind == "square":
                        return sp.pairs.weights @ (sp.pairs.margin(z)-2)**2 / 8
                    return sp.pairs.loss(z)
                g1, g3 = sp.backprop(u, v, kind)
                h = 1.e-6
                self.assertLess(abs((f(h)-f(-h))/(2*h) - g1@du - g3@dv), 1.e-7)
            if name.startswith("row"):
                A, _, b = sp.system(sp.pairs)
                np.testing.assert_allclose(response(sp)[1], sp.r3*(A.T@b)/norm(A.T@b), atol=1e-14)

    def test_bound_on_random_perturbations(self):
        a = graph()
        rng = np.random.default_rng(113)
        k = a.day == 3
        bound = refined_bound(a, 3)
        for trial in range(80):
            delta = rng.normal(size=(4, 768))
            direction = rng.normal(size=768)
            if trial % 2 == 0:
                delta[0] = 10*a.Z[k].mean((0, 1))
            h = a.H[k].copy()
            h[:, :, :4] = gelu(a.S[k] + a.r1*(a.Z[k] @ delta.T)/norm(delta))
            z = h @ (a.w + a.r3*direction/norm(direction))
            y = a.y[k].copy()
            self.assertGreaterEqual(Pairs(a.day[k], y).loss(z)-np.log(2), bound["lower"])
            y[y < 0] = trial % 7
            self.assertGreaterEqual(Pairs(a.day[k], y).loss(z)-np.log(2), bound["worst_completed"])


@unittest.skipUnless(os.environ.get("PRICE_INPUT"), "optional private archive")
class ArchiveChecks(unittest.TestCase):
    def test_readback(self):
        a = Archive(Path(os.environ["PRICE_INPUT"]))
        z, info = a.preview(a.L-a.P, a.l-a.p, a.r3)
        self.assertEqual(info["n1"]+info["n3"], 0)
        np.testing.assert_allclose(z, a.z0, atol=1e-12)
        with self.assertRaisesRegex(ValueError, "outside research radius"):
            a.preview(a.L-a.P, a.l-a.p, 0.)
        self.assertEqual(a.nundo, 2)

    def test_grid_refinement(self):
        a = Archive(Path(os.environ["PRICE_INPUT"]))
        for knots in (33, 129):
            rows = [refined_bound(a, d, knots) for d in a.days[3:]]
            self.assertGreater(np.mean([r["worst_completed"] for r in rows]), 0.)


if __name__ == "__main__":
    unittest.main()
