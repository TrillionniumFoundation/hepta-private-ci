"""Independent original-space oracles for the constrained dual-risk solver."""
import unittest
import numpy as np
from numpy.testing import assert_allclose
from scipy.linalg import null_space
from scipy.optimize import brentq, minimize
from dual_risk import DualRiskProblem


def risk_value(G, U):
    return 0.5 * float(np.sum((G @ U) ** 2))


def energy_value(Q, U):
    return 0.5 * float(np.sum(U * (Q @ U)))


def original_kkt(A, B, Q, G, multiplier):
    """Complete state/endpoint KKT solve; no solver helpers or whitening."""
    d, m, outputs = Q.shape[0], A.shape[0], B.shape[1]
    system = np.block([[Q + multiplier*(G.T@G), A.T],
                       [A, np.zeros((m,m))]])
    right = np.vstack([np.zeros((d, outputs)), B])
    full = np.linalg.solve(system, right)
    return full[:d], full[d:]


def kkt_budget_oracle(A, B, Q, G, budget):
    base, _ = original_kkt(A, B, Q, G, 0)
    if risk_value(G, base) <= budget:
        multiplier = 0.0
    else:
        upper = 1.0
        while risk_value(G, original_kkt(A,B,Q,G,upper)[0]) > budget:
            upper *= 2
            if upper > 2**45:
                raise AssertionError("independent KKT oracle failed to bracket")
        multiplier = brentq(lambda mu: risk_value(G,original_kkt(A,B,Q,G,mu)[0])-budget,
                            0,upper,xtol=1e-13,rtol=1e-13)
    update, dual = original_kkt(A,B,Q,G,multiplier)
    return update, dual, multiplier


def slsqp_oracle(A, B, Q, G, budget):
    """Optimize original d*K coordinates with endpoint and risk constraints."""
    d, outputs = Q.shape[0], B.shape[1]
    feasible = np.linalg.lstsq(A, B, rcond=None)[0]
    Z = null_space(A)
    floor = feasible + Z @ np.linalg.lstsq(G@Z, -G@feasible, rcond=None)[0]
    def shaped(x): return x.reshape(d, outputs)
    constraints = [
        {"type":"eq", "fun":lambda x:(A@shaped(x)-B).ravel(),
         "jac":lambda x:np.kron(A,np.eye(outputs))},
        {"type":"ineq", "fun":lambda x:budget-risk_value(G,shaped(x)),
         "jac":lambda x:-(G.T@G@shaped(x)).ravel()},
    ]
    result=minimize(lambda x:energy_value(Q,shaped(x)),floor.ravel(),
        jac=lambda x:(Q@shaped(x)).ravel(),constraints=constraints,method='SLSQP',
        options={'ftol':1e-12,'maxiter':1000})
    if not result.success:
        raise AssertionError('independent SLSQP failure: '+result.message)
    return shaped(result.x), result


class DualRiskTests(unittest.TestCase):
    def simple_problem(self):
        return DualRiskProblem(np.array([[1.,1.]]),np.array([[1.]]),
                               np.eye(2),np.array([[2.,0.]]))

    def test_analytic_three_budgets_and_zero_risk(self):
        p=self.simple_problem()
        for budget,expected in ((0.5,[0.5,0.5]),(0.08,[0.2,0.8]),
                                (0.02,[0.1,0.9]),(0.,[0.,1.])):
            with self.subTest(budget=budget):
                result=p.solve(budget)
                self.assertTrue(result.diagnostics['accepted'],result.diagnostics)
                assert_allclose(result.update[:,0],expected,atol=2e-8,rtol=2e-8)
                self.assertLessEqual(p.risk(result.update),budget)
                assert_allclose(np.array([[1.,1.]])@result.update,[[1.]],atol=1e-10)
                if budget==0:
                    self.assertIsNone(result.diagnostics['risk_multiplier'])
                    self.assertIsNone(result.diagnostics['dual_lower_bound'])

    def test_random_original_space_slsqp_and_kkt(self):
        for seed in (31,73,109,217):
            with self.subTest(seed=seed):
                rng=np.random.default_rng(seed)
                A=rng.normal(size=(2,5)); B=rng.normal(size=(2,2))
                M=rng.normal(size=(5,5)); Q=M.T@M+0.75*np.eye(5)
                G=rng.normal(size=(4,5))
                p=DualRiskProblem(A,B,Q,G)
                self.assertGreater(p.risk0,p.risk_floor+1e-8)
                budget=p.risk_floor+0.4*(p.risk0-p.risk_floor)
                solved=p.solve(budget)
                self.assertTrue(solved.diagnostics['accepted'],solved.diagnostics)
                actual=solved.update
                kkt,dual,multiplier=kkt_budget_oracle(A,B,Q,G,budget)
                slsqp,record=slsqp_oracle(A,B,Q,G,budget)
                assert_allclose(actual,kkt,rtol=2e-7,atol=2e-8)
                assert_allclose(actual,slsqp,rtol=2e-5,atol=5e-7)
                assert_allclose(A@actual,B,rtol=1e-9,atol=1e-9)
                self.assertLessEqual(risk_value(G,actual),budget+1e-12)
                assert_allclose(Q@kkt+multiplier*G.T@G@kkt+A.T@dual,
                                np.zeros_like(kkt),atol=2e-9)
                self.assertLess(abs(energy_value(Q,actual)-record.fun),2e-8)

    def test_multiplier_family_matches_original_kkt(self):
        rng=np.random.default_rng(902)
        A=rng.normal(size=(2,5));B=rng.normal(size=(2,2))
        M=rng.normal(size=(5,5));Q=M.T@M+np.eye(5);G=rng.normal(size=(3,5))
        p=DualRiskProblem(A,B,Q,G)
        risks=[];energies=[]
        for multiplier in (0.,0.01,0.1,1.,10.,100.):
            candidate=p.at_multiplier(multiplier)
            expected,_=original_kkt(A,B,Q,G,multiplier)
            assert_allclose(candidate,expected,atol=5e-9,rtol=2e-8)
            risks.append(p.risk(candidate));energies.append(p.energy(candidate))
        self.assertTrue(np.all(np.diff(risks)<=1e-9))
        self.assertTrue(np.all(np.diff(energies)>=-1e-9))

    def test_positive_floor_and_infeasible_budget(self):
        p=DualRiskProblem(np.array([[1.,0.]]),np.array([[1.]]),np.eye(2),np.eye(2))
        self.assertAlmostEqual(p.risk_floor,0.5,places=10)
        assert_allclose(p.solve(0.5).update,[[1.],[0.]],atol=1e-10)
        refused=p.solve(0.49)
        self.assertIsNone(refused.update)
        self.assertFalse(refused.diagnostics['accepted'])
        self.assertEqual(refused.diagnostics['status'],'below_computed_risk_floor')

    def test_consistent_redundant_and_conflicting_endpoint(self):
        A=np.array([[1.,1.],[2.,2.]])
        p=DualRiskProblem(A,np.array([[1.],[2.]]),np.eye(2),np.array([[2.,0.]]))
        assert_allclose(p.solve(0.08).update,[[0.2],[0.8]],atol=2e-8)
        with self.assertRaises(ValueError):
            DualRiskProblem(A,np.array([[1.],[3.]]),np.eye(2),np.array([[2.,0.]]))

    def test_zero_risk_factor(self):
        p=DualRiskProblem(np.array([[1.,1.]]),np.array([[1.]]),np.eye(2),np.zeros((1,2)))
        assert_allclose(p.solve(0.).update,[[0.5],[0.5]],atol=1e-10)
        self.assertEqual(p.risk0,0.)
        self.assertEqual(p.risk_floor,0.)

    def test_invalid_data_and_metric_rejection(self):
        base=[np.array([[1.,1.]]),np.array([[1.]]),np.eye(2),np.array([[2.,0.]])]
        for index in range(4):
            for kind in ('complex','nan'):
                with self.subTest(index=index,kind=kind):
                    values=[x.copy() for x in base]
                    if kind=='complex': values[index]=values[index].astype(complex)
                    else: values[index].flat[0]=np.nan
                    with self.assertRaises(ValueError): DualRiskProblem(*values)
        for Q in (np.diag([1.,0.]),np.diag([1.,-1.]),np.array([[1.,0.5],[0.,1.]])):
            with self.subTest(Q=Q.tolist()):
                with self.assertRaises(ValueError): DualRiskProblem(base[0],base[1],Q,base[3])
        p=self.simple_problem()
        for bad in (float('nan'),float('inf'),complex(1,0)):
            with self.subTest(budget=repr(bad)):
                with self.assertRaises(ValueError): p.solve(bad)
        self.assertIsNone(p.solve(-1.).update)


if __name__=='__main__':
    unittest.main(verbosity=2)
