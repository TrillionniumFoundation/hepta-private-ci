"""Independent constrained optimization and analytic boundary checks."""

import json
import math
from pathlib import Path
import unittest

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, NonlinearConstraint, brentq, minimize
from scipy.special import betaln

from dirichlet_joint import (dirichlet_joint_bounds, dirichlet_kl_radius,
                             entropic_value, log_mixture_e, reverse_kl,
                             reverse_kl_maximum_law)


class DirichletJointTests(unittest.TestCase):
    oracle_records = []

    @classmethod
    def tearDownClass(cls):
        (Path(__file__).parent / "oracle_diagnostics.json").write_text(
            json.dumps(cls.oracle_records, indent=2) + "\n")

    def test_matches_independent_constrained_optimizer(self):
        rng = np.random.default_rng(721008)
        for size in (2, 3, 5, 8):
            for index in range(8):
                counts = rng.integers(5, 20, size=size)
                if index % 2:
                    counts[0] = 0
                p = counts / counts.sum()
                seen = p > 0
                y = rng.normal(size=size)
                radius = (.015, .15, .7, 1.5)[index % 4]
                q = reverse_kl_maximum_law(p, y, radius)

                def divergence(v):
                    if (v[seen] <= 0).any():
                        return 1e100
                    return float(np.sum(p[seen] * np.log(p[seen] / v[seen])))

                def jacobian(v):
                    out = np.zeros(size)
                    out[seen] = p[seen] / v[seen]
                    return out

                # These coordinate lower bounds follow from KL<=r and q<=1;
                # they do not remove any mathematically feasible point.
                entropy_term = float(p[seen] @ np.log(p[seen]))
                floors = np.zeros(size)
                floors[seen] = np.exp((entropy_term-radius)/p[seen])
                attempts = []
                accepted = []
                for fraction in (min(.1, -math.expm1(-radius/2)), 0.):
                    start = (1-fraction)*p + fraction/size
                    oracle = minimize(lambda v: -float(v @ y), start,
                                      jac=lambda v: -y, method="SLSQP",
                                      bounds=list(zip(floors, np.ones(size))),
                                      constraints=[{"type":"eq", "fun":lambda v: v.sum()-1,
                                                    "jac":lambda v: np.ones(size)},
                                                   {"type":"ineq", "fun":lambda v: radius-divergence(v),
                                                    "jac":jacobian}],
                                      options={"ftol":1e-10, "maxiter":1500})
                    valid = bool(oracle.success and divergence(oracle.x)<=radius+2e-8
                                 and abs(oracle.x.sum()-1)<1e-9)
                    attempts.append({"method":"SLSQP","success":bool(oracle.success),"accepted":valid,
                                     "message":str(oracle.message),"kl":divergence(oracle.x),
                                     "value":float(oracle.x@y)})
                    if valid:
                        accepted.append(oracle)
                # An independent interior-point method is always run as well.
                # SLSQP can report success at a measurable suboptimal point;
                # the original discrepancy is retained in oracle_first_failure.json.
                def constraint_hessian(v, multiplier):
                    diagonal=np.zeros(size)
                    diagonal[seen]=multiplier[0]*p[seen]/v[seen]**2
                    return np.diag(diagonal)
                fraction=min(.1,-math.expm1(-radius/2))
                trust=minimize(lambda v:-float(v@y),(1-fraction)*p+fraction/size,
                               jac=lambda v:-y,hess=lambda v:np.zeros((size,size)),
                               method="trust-constr",bounds=Bounds(floors,np.ones(size),keep_feasible=True),
                               constraints=[LinearConstraint(np.ones((1,size)),1,1),
                                            NonlinearConstraint(divergence,-np.inf,radius,
                                                                jac=lambda v:-jacobian(v),
                                                                hess=constraint_hessian)],
                               options={"gtol":1e-11,"xtol":1e-12,"barrier_tol":1e-12,
                                        "initial_barrier_parameter":1e-9,
                                        "initial_barrier_tolerance":1e-8,"maxiter":2000})
                valid=bool(trust.success and divergence(trust.x)<=radius+2e-8
                           and abs(trust.x.sum()-1)<1e-9)
                attempts.append({"method":"trust-constr","success":bool(trust.success),"accepted":valid,
                                 "message":str(trust.message),"kl":divergence(trust.x),
                                 "value":float(trust.x@y),"optimality":float(trust.optimality),
                                 "barrier_parameter":float(trust.barrier_parameter)})
                if valid:
                    accepted.append(trust)
                self.oracle_records.append({"support":size,"case":index,"radius":radius,
                                            "attempts":attempts,"candidate_value":float(q@y)})
                self.assertTrue(accepted, str(attempts))
                self.assertLessEqual(reverse_kl(p, q), radius+2e-9)
                best=max(accepted,key=lambda result: float(result.x@y))
                self.assertAlmostEqual(float(q@y),float(best.x@y),delta=4e-7)

    def test_unseen_boundary_preserves_seen_mass(self):
        p=np.array([.6,.4,0.]);radius=.7
        q=reverse_kl_maximum_law(p,[1,1,3],radius)
        np.testing.assert_allclose(q,[.6*math.exp(-radius),.4*math.exp(-radius),
                                      -math.expm1(-radius)],atol=1e-14)
        self.assertAlmostEqual(reverse_kl(p,q),radius)
        q=reverse_kl_maximum_law([.4,.6,0,0],[0,1,3,3],2.)
        self.assertGreater(q[2],0)
        self.assertEqual(q[3],0)
        self.assertAlmostEqual(reverse_kl([.4,.6,0,0],q),2.,places=12)

    def test_hand_solved_three_atom_branch_transition(self):
        critical=math.log(3/(2*math.sqrt(2)))
        for radius in (.01,critical-1e-8,critical,critical+1e-8,.7):
            if radius<=critical:
                high=(1+math.sqrt(-math.expm1(-2*radius)))/2
                expected=np.array([1-high,high,0])
            else:
                mass=math.exp(critical-radius)
                expected=np.array([mass/3,2*mass/3,1-mass])
            actual=reverse_kl_maximum_law([.5,.5,0],[0,1,2],radius)
            np.testing.assert_allclose(actual,expected,atol=2e-13,rtol=1e-12)

    def test_ties_constants_zero_radius_and_singleton(self):
        p=np.array([.25,.75,0.])
        for y in ([2,2,1],[2,2,2]):
            np.testing.assert_array_equal(reverse_kl_maximum_law(p,y,9),p)
        np.testing.assert_array_equal(reverse_kl_maximum_law(p,[0,1,9],0),p)
        self.assertEqual(reverse_kl_maximum_law([1],[7],2)[0],1)
        q=reverse_kl_maximum_law([.5,.5,0],[0,1,1],.7)
        high=(1+math.sqrt(-math.expm1(-1.4)))/2
        np.testing.assert_allclose(q,[1-high,high,0],atol=2e-13)

    def test_binary_endpoints_match_independent_beta_roots(self):
        for counts in ([0,20],[3,17],[10,10],[20,0]):
            n,k=sum(counts),counts[0]
            normalizer=betaln(k+.5,n-k+.5)-betaln(.5,.5)
            def equation(p):
                return normalizer-(k*math.log(p) if k else 0)-((n-k)*math.log1p(-p) if n-k else 0)-math.log(20)
            lower=0 if k==0 else brentq(equation,1e-14,k/n-1e-14)
            upper=1 if k==n else brentq(equation,k/n+1e-14,1-1e-14)
            b=dirichlet_joint_bounds(counts,[-2,1],eta=1,row_count=1,alpha=.05)
            self.assertAlmostEqual(b.lower_law[0],upper,places=10)
            self.assertAlmostEqual(b.upper_law[0],lower,places=10)

    def test_confidence_equivalence_and_all_continuations(self):
        counts=[2,4,0,14];p=np.array(counts)/sum(counts)
        truth=np.array([.1,.2,.02,.68])
        r=dirichlet_kl_radius(counts,row_count=4,alpha=.05)
        self.assertAlmostEqual(log_mixture_e(counts,truth)-log_mixture_e(counts,p),
                               sum(counts)*reverse_kl(p,truth),places=12)
        self.assertLess(reverse_kl(p,truth),r)
        rng=np.random.default_rng(721009)
        for _ in range(50):
            x=rng.normal(size=4)+rng.normal(size=3)[[0,1,1,2]]
            b=dirichlet_joint_bounds(counts,x,eta=.7,row_count=4,alpha=.05)
            actual=entropic_value(truth,x,.7)
            self.assertLessEqual(b.lower,actual+1e-10)
            self.assertGreaterEqual(b.upper,actual-1e-10)

    def test_stable_small_and_separated_exponential_moments(self):
        counts,x=[0,3,17],np.array([-8.,.2,1.5])
        b=dirichlet_joint_bounds(counts,x,eta=1,row_count=2,alpha=.05)
        shifted=dirichlet_joint_bounds(counts,x+100,eta=1,row_count=2,alpha=.05)
        scaled=dirichlet_joint_bounds(counts,x*.001,eta=1000,row_count=2,alpha=.05)
        self.assertAlmostEqual(shifted.lower,b.lower+100,places=12)
        self.assertAlmostEqual(scaled.lower,b.lower*.001,places=12)
        tiny=dirichlet_joint_bounds(counts,x,eta=1e-9,row_count=2,alpha=.05)
        self.assertAlmostEqual(tiny.lower,float(tiny.lower_law@x),places=6)
        separated=dirichlet_joint_bounds([10,10,0],[100,101,0],eta=1,row_count=1,alpha=.05)
        high=(1+math.sqrt(-math.expm1(-2*separated.radius)))/2
        expected=entropic_value([1-high,high,0],[100,101,0],1)
        self.assertAlmostEqual(separated.upper,expected,places=11)

    def test_invalid_and_unrepresentable_inputs_reject(self):
        for eta in (0,-1,math.inf,math.nan):
            with self.assertRaises(ValueError):
                dirichlet_joint_bounds([0,3,17],[-8,.2,1.5],eta=eta,row_count=2,alpha=.05)
        for bad in ([0,0],[True,2],[1.0,2],[-1,2]):
            with self.assertRaises(ValueError):
                dirichlet_kl_radius(bad,row_count=1,alpha=.05)
        with self.assertRaises(ArithmeticError):
            reverse_kl_maximum_law([.9,.1],[1.,0.],200.)
        with self.assertRaises(ArithmeticError):
            dirichlet_joint_bounds([1,1],[0,701],eta=1,row_count=1,alpha=.05)
        with self.assertRaises(ArithmeticError):
            entropic_value([.5,.5],[0.,1.],math.ulp(0.))
        with self.assertRaises(ArithmeticError):
            entropic_value([.5,.5],[0.,1e-20],3e-308)
        with self.assertRaises(ArithmeticError):
            entropic_value([1-1e-16,1e-16],[0.,5e15],math.ulp(0.))
        with self.assertRaises(ArithmeticError):
            entropic_value([1-1e-16,1e-16],[0.,1.],np.finfo(float).tiny)


if __name__=="__main__":
    unittest.main()
