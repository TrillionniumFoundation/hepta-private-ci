"""Exact finite checks and independent forward ODE for multi_coupling_bench."""
from fractions import Fraction as F
from functools import lru_cache
from itertools import combinations, product
import unittest
import numpy as np
from scipy.integrate import solve_ivp

if __package__:
    from . import multi_coupling as mc
    from . import multi_coupling_bench as bench
else:
    import multi_coupling as mc
    import multi_coupling_bench as bench


def discrete_schedules(role, loss):
    """Three exogenous candidate events with exact half-decay between events."""
    n = len(role)
    q = (F(1,2),)*n
    clock = F(n)
    rows = mc.vertices(q)

    @lru_cache(None)
    def val(a, b, left, mode):
        k = sum(mc.bit(a,i) if z > 0 else 1-mc.bit(a,i) for i,z in enumerate(role))
        b = (b+k)/2
        if left == 0:
            return loss(b)
        stay = val(a,b,left-1,mode)

        def reward(row):
            return stay + sum(r*(val(a^m,b,left-1,mode)-stay) for m,r in row)/clock

        if mode == "min":
            return min(map(reward,rows))
        if mode == "max":
            return max(map(reward,rows))
        if mode == "cancel":
            return reward(mc.cancel(a,q,role))
        return reward(mc.aligned(a,q,role))

    for a in range(1 << n):
        for b in (F(0),F(1,3)):
            assert val(a,b,3,"min") == val(a,b,3,"cancel")
            assert val(a,b,3,"max") == val(a,b,3,"aligned")


def forward_variance(model, initial, policy, horizon):
    """Independent forward probabilities, joint first moments and B second moment."""
    n, ns = model.n, 1 << model.n
    bits = np.array([[mc.bit(a,i) for i in range(n)] for a in range(ns)],float)
    generator = np.zeros((ns, ns))
    for a, q in enumerate(model.hazards):
        for m,v in policy(a,q):
            generator[a,a^m] += float(v)
            generator[a,a] -= float(v)
    drive = bits * model.c
    offset = ns + ns*n

    def deriv(_, x):
        p, first, second = x[:ns], x[ns:offset].reshape(ns,n), x[offset:].reshape(n,n)
        prod = drive.T @ first
        return np.concatenate((generator.T@p,
            (generator.T@first - model.k*first + p[:,None]*drive).ravel(),
            (prod + prod.T - (model.k[:,None]+model.k[None,:])*second).ravel()))

    start = np.zeros(offset + n*n)
    start[initial] = 1.
    sol = solve_ivp(deriv,(0.,horizon),start,rtol=1e-11,atol=1e-14,method="DOP853")
    assert sol.success
    x = sol.y[:,-1]
    b = x[ns:offset].reshape(ns,n).sum(axis=0)
    covariance = x[offset:].reshape(n,n) - np.outer(b,b)
    return np.trace(model.W@covariance@model.W.T)


class Tests(unittest.TestCase):
    def test_extreme_intersections(self):
        pairs = list(combinations(range(4),2))
        for q in [(1,1,1,1), (1,3,1,3), (1,2,3,4), (0,2,2,4)]:
            for flags in product((False,True),repeat=len(pairs)):
                full = {p for p,v in zip(pairs,flags) if v}
                requested = [(i,j,1 if (i,j) in full else -1) for i,j in pairs]
                row = mc.laminar(q, full)
                self.assertEqual(row is None, mc.pair_action(0,q,requested) is None)
                if row is not None:
                    self.assertEqual(mc.marginals(4,row), q)
                    for i,j in pairs:
                        target = min(q[i],q[j]) if (i,j) in full else 0
                        self.assertEqual(mc.overlap(row,i,j), target)

    def test_cycle_and_unequal(self):
        self.assertEqual(bench.exact_sign_check()["balanced"],393)
        data = bench.exact_cases()
        self.assertEqual(data["local_pairs"]["cycle_unequal"]["states"],list(range(16)))
        self.assertLess(len(data["local_pairs"]["cycle_equal"]["states"]),16)
        self.assertEqual(data["local_pairs"]["triangle"]["states"],[0,7])

    def test_viability(self):
        cases = bench.exact_cases()["viability"]
        self.assertEqual(cases["all_pair_sums"]["removed_layers"],
                         ((1,2,3,4,5,6),(0,7)))
        self.assertEqual(cases["total_and_difference"]["viable"],[1,2,3,4,5,6])
        self.assertEqual(cases["two_sums_one_difference"]["viable"],list(range(8)))
        for case in cases.values():
            n = len(case["roles"][0])
            for a in case["viable"]:
                row = tuple((m,F(v)) for m,v in case["policy"][str(a)])
                self.assertEqual(mc.marginals(n,row),(F(1,2),)*n)
                for m,_ in row:
                    self.assertIn(a^m,case["viable"])
                    self.assertTrue(all(mc.role_ok(a,m,w) for w in case["roles"]))

    def test_constructive_large(self):
        n = 100
        q = tuple(F(i%9,8) for i in range(n))
        a = sum(1<<i for i in range(n) if i%5==0)
        tau = tuple(1 if i%3 else -1 for i in range(n))
        x = mc.aligned(a,q,tau)
        y = mc.cancel(a,q,tau)
        self.assertEqual(mc.marginals(n,x),q)
        self.assertEqual(mc.marginals(n,y),q)
        drift = sum(tau[i]*(1-2*mc.bit(a,i))*q[i] for i in range(n))
        for m,r in y:
            self.assertIn(sum(tau[i]*mc.jump(a,m,i) for i in range(n)), (0,mc.sign(drift)))
        for i,j in combinations(range(n),2):
            aligned = tau[i]*tau[j]*(1-2*mc.bit(a,i))*(1-2*mc.bit(a,j))>0
            self.assertEqual(mc.overlap(x,i,j),min(q[i],q[j]) if aligned else 0)

    def test_discrete_convex(self):
        for z in [(1,1,1), (1,-1,1), (1,-1,-1,1)]:
            for loss in (lambda x:(x-1)**2,lambda x:(x-F(3,2))**4,
                         lambda x:max(F(0), F(5,4)-x)):
                discrete_schedules(z, loss)

    def test_conflicting_powers(self):
        case = bench.quartic_conflict()
        self.assertGreater(F(case["normalized_loss_gap_at_least"]), F(1,100000000))
        self.assertEqual([x["optimum_unit_rates"] for x in case["checks"]],[31,513,546])

    def test_quadratic_closed(self):
        for t in (.5,2.):
            s = bench.symmetric(t)
            self.assertAlmostEqual(s['sum_min'], s['single_closed'], 11)
            self.assertAlmostEqual(s['sum_independent'],3*s['single_closed'],11)
            self.assertAlmostEqual(s['shared_pair_min'],4*s['single_closed'],11)

    def test_independent_forward(self):
        model = bench.Quadratic([F(1,4),F(2,5),F(3,4)],[1,F(4,5),F(6,5)],
                                [(-3,-2,0),(4,-4,-2)])
        for policy in (lambda a,q: mc.independent(q),lambda a,q: mc.aligned(a,q,(1,-1,1)),
                       lambda a,q: mc.cancel(a,q,(1,-1,-1))):
            vf = model.solve(2.,policy)
            for initial in (0,1,6,7):
                self.assertAlmostEqual(forward_variance(model,initial,policy,2.),
                                       vf[initial],11)


if __name__ == '__main__':
    unittest.main(verbosity=2)
