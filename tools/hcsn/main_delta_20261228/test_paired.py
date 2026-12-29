"""Numerical and admission checks for the pinned Dirichlet trial."""
from decimal import Decimal, localcontext
import math
import os
from pathlib import Path
import unittest

import numpy as np
import paired as p
import witness as w


class CheckBounds(unittest.TestCase):
    def test_known_binary_support_including_unseen_loss(self):
        y = np.asarray([[-1.,5.]])
        for radius in (.001, .1, 1.):
            actual = p.upper(y, np.array([1.,0.]), radius)[0]
            self.assertGreaterEqual(actual, 5.-6*math.exp(-radius)-1e-12)
        self.assertLess(p.upper(y, np.array([1.,0.]), .001)[0], 0.)
        self.assertGreater(p.upper(y, np.array([1.,0.]), 1.)[0], 0.)

    def test_chord_all_charges(self):
        rng = np.random.default_rng(5)
        hits = rng.integers(0, 6, size=(80,2))
        bill = rng.integers(0, 3*w.U, size=(80,2))
        fee = bill.astype(float)/w.U
        precise = w.endpoint_bounds(hits, bill)
        left, right = p.envelope(hits, fee)
        np.testing.assert_allclose(np.asarray(precise, dtype=float)/w.Q, left+right, atol=2e-12, rtol=1e-12)
        for j in range(16):
            for offset in np.linspace(0, 1., 31):
                x = np.exp(-hits+(1+(j+offset)/16)*fee)
                bound = (left[j]+right[j])*(1-offset)+(left[j+16]+right[j+16])*offset
                self.assertTrue(np.all(x[:,0]-x[:,1] <= bound+1e-11))

    def test_endpoints_alone_do_not_suffice(self):
        # Baseline cost is a mixture of zero and large marginal fees.
        # Candidate and incumbent values are arbitrarily close at either boundary.
        # The arithmetic/geometric mean gap changes the comparison in the interior.
        m = np.array([0., 2.])
        mix = np.array([.96,.04])
        a,b = [math.log(float(mix @ np.exp(k*m))) for k in (1,2)]
        cost = b-a
        hits = np.column_stack([np.full(2, cost-a+.01), np.zeros(2)])
        fees = np.column_stack([np.full(2, cost), m])
        def gap(k):
            return float(mix @ (np.exp(k*fees-hits)@np.array([1.,-1.])))
        self.assertLess(max(gap(1),gap(2)), 0.)
        self.assertGreater(gap(1.5), 0.)
        x,y = p.envelope(hits,fees)
        self.assertGreater(p.screens(x,y,mix,0.)['paired'], 0.)

    def test_shared_law_dominates_separate(self):
        a = np.array([[.99, 10.99]])
        b = np.array([[-1., -11.]])
        scores = p.screens(a,b,np.array([.5,.5]), .01)
        self.assertLess(scores['paired'], 0.)
        self.assertGreater(scores['separate'], 0.)

    def test_log_factorial_bounds(self):
        with localcontext() as ctx:
            ctx.prec = 75
            for n in [0, 1, 13, 64, 65, 257, 996, 4096]:
                x = Decimal(math.factorial(n)).ln()*w.L
                low, high = w.fact(n)
                self.assertLessEqual(low, x)
                self.assertGreaterEqual(high, x)

    def test_gamma_integer_enclosure(self):
        with localcontext() as ctx:
            ctx.prec = 66
            for counts in [[7], [0,3], [0,10,5], [0,702,91], [150,211,100,370]]:
                n,k = sum(counts),len(counts)
                denominator = math.prod(k + 2*j for j in range(n))
                numerator = math.prod(math.prod(1+2*j for j in range(x)) for x in counts)
                mle = sum(Decimal(x)*(Decimal(x)/n).ln() for x in counts if x)
                exact = (Decimal(3200*denominator)/numerator).ln() + mle
                bound = Decimal(w.radius_upper(counts))/w.L
                self.assertGreaterEqual(bound, exact)
                self.assertLess(bound-exact, Decimal('.001'))

    def test_witness_respects_loss_and_atom_count(self):
        counts = [2**16,0]
        nr = w.radius_upper(counts)
        self.assertEqual(w.witness([-w.Q,w.Q],counts,nr)[0],'positive')
        self.assertEqual(w.witness([w.Q,-w.Q],counts,nr)[0],'inconclusive')
        with self.assertRaises(ValueError):
            w.witness([-w.Q],counts,nr)
        with self.assertRaises(ValueError):
            w.radius_upper([2,True])

    def test_finite_profiles(self):
        for x in (np.inf, np.nan, -1.):
            with self.assertRaises(ValueError):
                p.upper(np.ones((1,2)),np.array([.5,.5]),x)
        with self.assertRaises(ValueError):
            p.envelope(np.zeros((1,2)), np.array([[-1.,1.]]))

    def test_dual_vs_upstream_reverse_kl(self):
        module = p.upstream(Path(os.environ['C2C']))
        rng = np.random.default_rng(228)
        for n in [2,3,8,25]:
            for i in range(9):
                counts = rng.integers(1, 32, size=n)
                if i % 2:
                    counts[-1] = 0
                r = module.dirichlet_kl_radius(counts, row_count=160, alpha=.05, beta=.5)
                z = counts/counts.sum()
                y = rng.normal(size=(2,n))
                worst = [module.reverse_kl_maximum_law(z,v,r)@v for v in y]
                self.assertTrue(np.all(p.upper(y,z,r) >= np.asarray(worst)-1e-10))


if __name__ == '__main__':
    unittest.main()
