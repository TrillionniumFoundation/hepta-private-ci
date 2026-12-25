"""Independent analytic/dense/finite-difference tests; no natural-data access."""
import math
import unittest
from unittest import mock
import numpy as np
from ce_newton_reference import FullVocabularyNewton, Ledger, logsumexp

def fixture(seed=71, scales=None):
    rng = np.random.default_rng(seed)
    h = rng.normal(size=(11,4))
    p = rng.normal(size=(7,4))
    if scales is not None:
        h *= np.asarray(scales)
        p *= np.asarray(scales)
    labels = np.asarray([1,4,6,1,6,4,1,4,6,1,4])
    z = rng.normal(size=(11,9))
    classes = np.unique(labels)
    columns = np.searchsorted(classes, labels)
    complement = np.ones(9,dtype=bool); complement[classes]=False
    rest = logsumexp(z[:,complement])
    gp = p.T @ p / len(p)
    return h,p,z,labels,classes,columns,rest,gp

def make(rho=.1,beta=16,scales=None):
    h,p,z,labels,classes,columns,rest,gp = fixture(scales=scales)
    regularizer = rho * np.trace(h.T @ h / len(h)) / h.shape[1]
    solver = FullVocabularyNewton(h,z[:,classes],rest,columns,gp,regularizer,beta)
    return solver,(h,p,z,labels,classes)

def full_oracle(data, delta, regularizer, beta):
    h,p,z,labels,classes = data
    scores = z.copy()
    scores[:,classes] += h @ delta
    normalizer = logsumexp(scores)
    probabilities = np.exp(scores-normalizer[:,None])
    error = probabilities[:,classes].copy()
    columns = np.searchsorted(classes, labels)
    error[np.arange(len(h)), columns] -= 1
    protection = p @ delta
    value = float(np.mean(normalizer-scores[np.arange(len(h)),labels])
                  + beta*np.sum(protection**2)/(2*len(p))
                  + regularizer*np.sum(delta**2)/2)
    gradient = h.T @ error / len(h) + beta*p.T@protection/len(p) + regularizer*delta
    return value,gradient

class NewtonQualification(unittest.TestCase):
    def test_full_vocabulary_objective_gradient_and_hvp(self):
        solver,data = make()
        rng=np.random.default_rng(11)
        delta=rng.normal(size=(4,3))*.2
        direction=rng.normal(size=delta.shape)
        state=solver.state(delta)
        value,gradient=full_oracle(data,delta,solver.regularizer,solver.beta)
        np.testing.assert_allclose(state["objective"],value,rtol=2e-14,atol=2e-14)
        np.testing.assert_allclose(state["gradient"],gradient,rtol=2e-13,atol=2e-13)
        epsilon=2e-6
        _,plus=full_oracle(data,delta+epsilon*direction,solver.regularizer,solver.beta)
        _,minus=full_oracle(data,delta-epsilon*direction,solver.regularizer,solver.beta)
        np.testing.assert_allclose(solver.hvp(state,direction),(plus-minus)/(2*epsilon),rtol=2e-9,atol=2e-9)

    def test_hessian_couples_classes_and_keeps_complement(self):
        solver=FullVocabularyNewton(np.ones((1,1)),np.zeros((1,2)),np.log(np.array([2.])),
                                    np.array([0]),np.zeros((1,1)),.1,0)
        state=solver.state(np.zeros((1,2)))
        # Four equally likely full-vocabulary classes; two are writable.
        np.testing.assert_allclose(state["probabilities"],[[.25,.25]],rtol=0,atol=1e-16)
        actual=solver.hvp(state,np.array([[1.,0.]]))
        np.testing.assert_allclose(actual,[[.2875,-.0625]],rtol=0,atol=1e-15)
        self.assertNotAlmostEqual(float(actual[0,1]),-.25)  # would be editable-only renormalization

    def test_global_pcg_direction_matches_independent_dense_hessian(self):
        solver,data=make(.001,1)
        delta=np.random.default_rng(12).normal(size=(4,3))*.01
        state=solver.state(delta)
        h,p,z,labels,classes=data
        scores=z.copy(); scores[:,classes]+=h@delta
        probabilities=np.exp(scores-logsumexp(scores)[:,None])[:,classes]
        matrix=np.kron(solver.q,np.eye(3))
        for row,probability in zip(h,probabilities):
            covariance=np.diag(probability)-np.outer(probability,probability)
            matrix+=np.kron(np.outer(row,row),covariance)/len(h)
        direction,report=solver.pcg_direction(state,1e-11,4096,Ledger())
        expected=np.linalg.solve(matrix,-state["gradient"].reshape(-1)).reshape(4,3)
        self.assertTrue(report["forcing_met"])
        np.testing.assert_allclose(direction,expected,rtol=3e-10,atol=3e-11)

    def test_whitened_global_spectral_bound(self):
        solver,_=make(1e-6,256)
        state=solver.state(np.random.default_rng(13).normal(size=(4,3)))
        basis=np.eye(12)
        matrix=np.column_stack([solver.hvp(state,e.reshape(4,3)).reshape(-1) for e in basis])
        transform=np.kron(np.linalg.inv(solver.factor.T),np.eye(3))
        whitened=transform.T@matrix@transform
        values=np.linalg.eigvalsh((whitened+whitened.T)/2)
        hbar=np.linalg.solve(solver.factor,solver.h.T).T
        upper=1+.5*np.linalg.eigvalsh(hbar.T@hbar/len(hbar))[-1]
        self.assertGreaterEqual(values[0],1-1e-11)
        self.assertLessEqual(values[-1],upper+1e-11)

    def test_all_original_nine_fixture_parameters_meet_external_gate(self):
        for rho in (1e-6,.001,.1):
            for beta in (1,16,256):
                with self.subTest(rho=rho,beta=beta):
                    solver,data=make(rho,beta)
                    delta,report=solver.fit()
                    value,gradient=full_oracle(data,delta,solver.regularizer,solver.beta)
                    self.assertTrue(report["converged"],report)
                    self.assertLessEqual(np.linalg.norm(gradient)/max(1,report["initial_gradient_frobenius"]),1e-7)
                    np.testing.assert_allclose(value,report["final_objective"],rtol=1e-13,atol=1e-13)
                    self.assertLessEqual(report["core_oracle_calls"]+2,10000)
                    self.assertEqual(report["accepted_steps"],len(report["trace"]))

    def test_ill_conditioned_feature_penalty_fixture(self):
        solver,data=make(1e-6,256,scales=[.01,.1,10.,100.])
        delta,report=solver.fit()
        value,gradient=full_oracle(data,delta,solver.regularizer,solver.beta)
        self.assertGreater(np.linalg.cond(solver.q),1e6)
        self.assertTrue(report["converged"],report)
        self.assertLessEqual(np.linalg.norm(gradient)/max(1,report["initial_gradient_frobenius"]),1e-7)
        self.assertAlmostEqual(value,report["final_objective"],places=11)

    def test_original_gradient_gate_not_whitened_gradient_gate(self):
        solver,data=make(1e-6,256,scales=[1.,10.,100.,1000.])
        delta,report=solver.fit()
        _,gradient=full_oracle(data,delta,solver.regularizer,solver.beta)
        self.assertTrue(report["converged"],report)
        self.assertLessEqual(np.linalg.norm(gradient)/max(1,report["initial_gradient_frobenius"]),1e-7)

    def test_local_line_difference_matches_full_objective_for_large_and_boundary_updates(self):
        solver,_=make(.1,1)
        rng=np.random.default_rng(14)
        delta=rng.normal(size=(4,3))*.1
        state=solver.state(delta)
        for magnitude in (1e-4,1.,100.):
            direction=rng.normal(size=(4,3))*magnitude
            projected,qdirection=solver.direction_data(direction)
            actual=solver.line_difference(state,direction,projected,qdirection,1.)
            expected=solver.state(delta+direction)["objective"]-state["objective"]
            np.testing.assert_allclose(actual,expected,rtol=1e-11,atol=1e-11)
        single=FullVocabularyNewton(np.ones((1,1)),np.zeros((1,1)),np.zeros(1),
                                    np.zeros(1,dtype=int),np.zeros((1,1)),.1,0)
        zero=single.state(np.zeros((1,1)))
        for x in (-40.,np.nextafter(-40.,0.),np.nextafter(40.,0.),40.):
            direction=np.array([[x]])
            projected,qdirection=single.direction_data(direction)
            actual=single.line_difference(zero,direction,projected,qdirection,1.)
            expected=single.state(direction)["objective"]-zero["objective"]
            self.assertAlmostEqual(actual,expected,places=11)

    def test_global_budget_preserves_last_accepted_point(self):
        solver,_=make()
        delta,report=solver.fit(maximum_oracles=5)
        self.assertFalse(report["converged"])
        self.assertIn("OracleBudget",report["failure"])
        self.assertEqual(report["accepted_steps"],0)
        np.testing.assert_array_equal(delta,np.zeros_like(delta))
        self.assertLessEqual(report["core_oracle_calls"]+2,5)
        self.assertIsNone(report["terminal_evaluation_failure"])

    def test_trial_gradient_exception_cannot_commit_unaccepted_state(self):
        solver,_=make()
        original=solver.state
        def failing(delta,ledger=None,final=False):
            if np.any(delta) and not final:
                if ledger is not None:
                    ledger.take("objective_gradient",final=final)
                raise ValueError("forced candidate gradient failure")
            return original(delta,ledger,final)
        with mock.patch.object(solver,"state",side_effect=failing):
            delta,report=solver.fit()
        self.assertFalse(report["converged"])
        self.assertIn("forced candidate",report["failure"])
        self.assertEqual(report["accepted_steps"],0)
        np.testing.assert_array_equal(delta,np.zeros_like(delta))
        self.assertTrue(report["last_accepted_state_preserved"])

    def test_actual_armijo_acceptance_records_and_monotone_objective(self):
        solver,_=make(1e-6,1)
        _,report=solver.fit()
        self.assertTrue(report["converged"])
        for row in report["trace"]:
            self.assertTrue(row["accepted"])
            self.assertLess(row["directional_derivative"],0)
            self.assertLessEqual(row["local_objective_difference"],
                                 1e-4*row["alpha"]*row["directional_derivative"])
            self.assertLessEqual(row["after_objective"],row["before_objective"]+1e-12)
            self.assertLessEqual(row["cg"]["true_preconditioned_residual"],
                                 row["cg"]["forcing"]*row["cg"]["initial_preconditioned_residual"])

    def test_initial_state_exception_retains_consumed_oracle(self):
        solver,_=make()
        def fail_initial(delta,ledger=None,final=False):
            ledger.take("objective_gradient",final=final)
            raise ValueError("injected initial state failure after charged oracle")
        with mock.patch.object(solver,"state",side_effect=fail_initial) as called:
            delta,report=solver.fit()
        self.assertFalse(report["converged"])
        self.assertEqual(report["failure_stage"],"initial_objective_gradient")
        self.assertEqual(report["core_oracle_calls"],1)
        self.assertEqual(report["oracle_counts"]["objective_gradient"],1)
        self.assertEqual(called.call_count,1)
        self.assertFalse(report["terminal_evaluation_attempted"])
        self.assertFalse(report["initial_state_evaluated"])
        self.assertEqual(report["accepted_steps"],0)
        np.testing.assert_array_equal(delta,np.zeros_like(delta))
        import json
        json.dumps(report,allow_nan=False)

    def test_initial_preconditioner_exception_retains_initial_gradient_count(self):
        solver,_=make()
        with mock.patch.object(solver,"precondition",side_effect=np.linalg.LinAlgError("injected initial preconditioner failure")):
            delta,report=solver.fit()
        self.assertFalse(report["converged"])
        self.assertEqual(report["failure_stage"],"initial_preconditioned_gradient")
        self.assertEqual(report["core_oracle_calls"],1)
        self.assertEqual(report["oracle_counts"]["objective_gradient"],1)
        self.assertTrue(report["initial_state_evaluated"])
        self.assertFalse(report["initial_preconditioner_succeeded"])
        self.assertFalse(report["terminal_evaluation_attempted"])
        self.assertEqual(report["accepted_steps"],0)
        self.assertIsNotNone(report["initial_objective"])
        np.testing.assert_array_equal(delta,np.zeros_like(delta))
        import json
        json.dumps(report,allow_nan=False)

    def test_zero_initial_gradient_returns_parent_without_newton_step(self):
        solver=FullVocabularyNewton(np.zeros((3,2)),np.zeros((3,2)),np.zeros(3),
                                    np.zeros(3,dtype=int),np.zeros((2,2)),.2,0)
        delta,report=solver.fit()
        self.assertTrue(report["converged"])
        self.assertEqual(report["accepted_steps"],0)
        self.assertEqual(report["gradient_frobenius"],0)
        self.assertEqual(report["core_oracle_calls"],2)
        np.testing.assert_array_equal(delta,np.zeros((2,2)))

if __name__=="__main__":
    unittest.main()
