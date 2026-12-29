import itertools
from fractions import Fraction
import unittest
import tempfile
from pathlib import Path
import numpy as np
from ridge_readout import DELTA, Metrics, RidgeStatistics, fit_window_bigram, mixed_probabilities, simplex_projection

def exact_simplex(z):
    for size in range(1, len(z) + 1):
        for active in itertools.combinations(range(len(z)), size):
            theta = (sum(z[i] for i in active) - 1) / size
            if all(z[i] > theta for i in active) and all(z[i] <= theta for i in range(len(z)) if i not in active):
                return [max(v - theta, Fraction(0)) for v in z]
    raise AssertionError("KKT active set missing")

class ReadoutTests(unittest.TestCase):
    def test_retained_targets_preserve_values_and_chunk_boundaries(self):
        m = Metrics(retain=True)
        p = mixed_probabilities(np.full((2,257),1/257))
        m.add(p[:1],np.array([256]));m.add(p[1:],np.array([1]))
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"targets.npz";receipt=m.save(path)
            with np.load(path,allow_pickle=False) as z:
                np.testing.assert_array_equal(z["target"],[256,1])
                np.testing.assert_array_equal(z["chunk_lengths"],[1,1])
                np.testing.assert_allclose(z["nll"],np.log(257),atol=1e-14)
                np.testing.assert_allclose(z["brier"],1-1/257,atol=1e-14)
                self.assertEqual(int(z["correct"].sum()),0)
            self.assertEqual(receipt["target_count"],2)
            self.assertFalse(receipt["includes_full_probability_matrix"])

    def test_independent_augmented_least_squares(self):
        rng = np.random.default_rng(204)
        x = rng.normal(size=(43, 5)) * np.arange(1, 6) + np.arange(5)
        y = rng.integers(0, 7, size=43)
        stat = RidgeStatistics(5, 7); stat.add(x, y)
        for lam in (1e-6, .2, 100.):
            model = stat.fit(lam)
            z = (x-x.mean(0))/x.std(0)
            design = np.column_stack((z, np.ones(len(x))))
            penalty = np.column_stack((np.sqrt(len(x)*lam)*np.eye(5), np.zeros(5)))
            truth = np.eye(7)[y]
            oracle = np.linalg.lstsq(np.vstack((design, penalty)), np.vstack((truth, np.zeros((5,7)))), rcond=None)[0]
            np.testing.assert_allclose(model.scores(x), design@oracle, rtol=2e-12, atol=2e-12)
            self.assertAlmostEqual(np.square(model.scores(x)-truth).sum(1).mean(), model.diagnostics["training_raw_surrogate_brier"], places=12)

    def test_chunked_moments_and_constant_intercept(self):
        rng=np.random.default_rng(205);x=rng.normal(size=(61,4));y=rng.integers(0,3,size=61)
        a,b=RidgeStatistics(4,3),RidgeStatistics(4,3);a.add(x,y)
        for lo,hi in ((0,7),(7,29),(29,61)):b.add(x[lo:hi],y[lo:hi])
        np.testing.assert_allclose(a.fit(.01).scores(x), b.fit(.01).scores(x), rtol=1e-12, atol=1e-12)
        c=RidgeStatistics(3,4);c.add(np.full((20,3),3.),np.array([0]*12+[1]*8));r=c.fit(100)
        np.testing.assert_array_equal(r.weight,np.zeros((3,4)))
        np.testing.assert_allclose(r.label_mean,[.6,.4,0,0],atol=0)

    def test_exact_rational_projection_oracle(self):
        for row in ([Fraction(1,5)]*3,[Fraction(-1,2),Fraction(1,3),Fraction(7,6)],
                    [Fraction(2),Fraction(-1),Fraction(0)],[Fraction(-3)]*3):
            np.testing.assert_allclose(simplex_projection([[float(x) for x in row]])[0],
                                       [float(x) for x in exact_simplex(row)],rtol=0,atol=2e-15)

    def test_projection_distance_permutation_and_uniform_metrics(self):
        z=np.random.default_rng(206).normal(size=(80,6));p=simplex_projection(z)
        for target in np.eye(6):
            self.assertTrue(np.all(np.square(p-target).sum(1)<=np.square(z-target).sum(1)+1e-12))
        np.testing.assert_allclose(p.sum(1),1.,atol=1e-15)
        order=[4,2,0,3,1,5]
        np.testing.assert_allclose(simplex_projection(z[:,order]),p[:,order],atol=2e-15)
        m=Metrics();m.add(mixed_probabilities(np.full((256,256),1/256)),np.arange(256));r=m.result(256)
        self.assertAlmostEqual(r["brier_per_target"],1-1/256,places=14)
        self.assertAlmostEqual(r["nll_nats_per_byte"],np.log(256),places=14)
        self.assertEqual(r["accuracy"],1/256)

    def test_invalid_inputs_do_not_turn_into_success(self):
        s=RidgeStatistics(2,3)
        for x,y in ((np.ones((2,2)),np.array([-1,1])),(np.ones((2,2)),np.array([0.,1.])),
                    (np.array([[np.nan,0.],[1.,0.]]),np.array([0,1]))):
            with self.assertRaises(ValueError):s.add(x,y)
            self.assertEqual(s.count,0)
        with self.assertRaises(ValueError):s.fit(.1)
        s.add(np.ones((2,2)),np.array([0,1]))
        for lam in (0,-1,float("nan"),float("inf")):
            with self.assertRaises(ValueError):s.fit(lam)
        for p in (np.array([[np.nan,0.]]),np.array([[.2,.2]]),np.array([[-.1,1.1]])):
            with self.assertRaises(ValueError):mixed_probabilities(p)
        q=mixed_probabilities(np.eye(4));self.assertTrue(np.all(q>=DELTA/4))

    def test_matched_bigram_independent_bincount(self):
        x=np.array([[[0,1,0,2],[2,2,1,0]]]);y=np.array([[[1,0,2,2],[2,1,0,1]]])
        counts=np.bincount((256*x+y).reshape(-1),minlength=256*256).reshape(256,256)+.1
        np.testing.assert_allclose(fit_window_bigram(x,y),counts/counts.sum(1,keepdims=True),rtol=0,atol=0)

if __name__ == "__main__":
    unittest.main()

