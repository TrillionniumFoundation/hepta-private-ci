"""Analytic and full-original-space checks of the fixed-tangent bound."""
import argparse
import hashlib
import io
import json
import math
from pathlib import Path
import time
import unittest
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit, logsumexp
from positive_risk_tangent_bound import positive_risk_tangent_bound


OBSERVATIONS = {}


class PositiveRiskBoundTests(unittest.TestCase):
    def test_01_analytic_active_risk_and_relaxed_protection(self):
        rho, budget, tau = .8, .02, .03
        alpha, target = -math.log(rho), math.log(rho/(1.-rho))
        p, f = np.array([[0., 0., 1.]]), np.array([[1., 0., 0.]])
        anchor = np.array([[0.], [target], [0.]])
        gradient = -(1.-rho)*np.ones((3, 1))
        mu = target/(1.-rho)
        result = positive_risk_tangent_bound(p, f, anchor, alpha, gradient, mu,
                                             alpha, budget, protection_tolerance=tau)
        report = result.diagnostics
        self.assertTrue(report["accepted"])
        exact_eta = target/math.sqrt(2*budget)-1.
        exact_bound = .5*target**2-target*math.sqrt(2*budget)+budget
        self.assertAlmostEqual(report["risk_multiplier"], exact_eta, places=10)
        self.assertAlmostEqual(report["dual_lower_bound"], exact_bound, places=12)
        self.assertAlmostEqual(float(result.equality_multiplier[0, 0]), target, places=12)
        self.assertAlmostEqual(report["relaxed_protection_dual_lower_bound"], exact_bound-tau*target, places=12)
        self.assertAlmostEqual(.5*float(np.sum((f @ result.quadratic_surrogate_minimizer)**2)), budget, places=12)
        oracle_results = {}
        for relaxed in (False, True):
            constraints = [dict(type="ineq", fun=lambda x:alpha-np.logaddexp(0., -np.sum(x)),
                                jac=lambda x:expit(-np.sum(x))*np.ones(3)),
                           dict(type="ineq", fun=lambda x:budget-.5*x[0]**2,
                                jac=lambda x:np.array([-x[0], 0., 0.]))]
            if relaxed:
                constraints.append(dict(type="ineq", fun=lambda x:np.array([tau-x[2], tau+x[2]]),
                    jac=lambda x:np.array([[0., 0., -1.], [0., 0., 1.]])))
            else:
                constraints.append(dict(type="eq", fun=lambda x:x[2], jac=lambda x:np.array([0., 0., 1.])))
            oracle = minimize(lambda x:.5*float(x@x), anchor.ravel(), jac=lambda x:x,
                method="SLSQP", constraints=constraints, options=dict(ftol=1e-13, maxiter=300))
            third = tau if relaxed else 0.
            exact = np.array([math.sqrt(2*budget), target-math.sqrt(2*budget)-third, third])
            self.assertTrue(oracle.success, oracle.message)
            self.assertLess(float(np.linalg.norm(oracle.x-exact)), 1e-8)
            energy = .5*float(oracle.x@oracle.x)
            lower = report["relaxed_protection_dual_lower_bound"] if relaxed else report["dual_lower_bound"]
            self.assertLessEqual(lower, energy+1e-10)
            oracle_results["relaxed" if relaxed else "exact"] = dict(energy=energy, lower=lower, gap=energy-lower)
        OBSERVATIONS["analytic_active_risk"] = dict(multiplier=report["risk_multiplier"],
            exact_multiplier=exact_eta, exact_tangent_bound=exact_bound,
            equality_multiplier=float(result.equality_multiplier[0, 0]), oracles=oracle_results)

    def test_02_scalar_boundary_cases_and_input_rejection(self):
        t = math.log(4.)
        p, f = np.array([[0., 0., 1.]]), np.array([[1., 0., 0.]])
        u, g = np.array([[0.], [t], [0.]]), -.2*np.ones((3, 1))
        alpha = -math.log(.8)
        inactive = positive_risk_tangent_bound(p, f, u, alpha, g, t/.2, alpha, 2.)
        self.assertTrue(inactive.diagnostics["accepted"])
        self.assertEqual(inactive.diagnostics["risk_multiplier"], 0.)
        self.assertAlmostEqual(inactive.diagnostics["dual_lower_bound"], 0., places=12)
        zero = positive_risk_tangent_bound(p, f, u, alpha, g, 0., alpha, .02)
        self.assertEqual(zero.diagnostics["dual_lower_bound"], 0.)
        self.assertEqual(zero.diagnostics["risk_multiplier"], 0.)
        for bad_budget in (0., -1., float("nan")):
            with self.assertRaises(ValueError):
                positive_risk_tangent_bound(p, f, u, alpha, g, 1., alpha, bad_budget)
        with self.assertRaises(ValueError):
            positive_risk_tangent_bound(np.vstack((p, p)), f, u, alpha, g, 1., alpha, .02)
        with self.assertRaises(ValueError):
            positive_risk_tangent_bound(p.astype(complex), f, u, alpha, g, 1., alpha, .02)
        with self.assertRaises(ValueError):
            positive_risk_tangent_bound(p, f, u, alpha, g, -1., alpha, .02)
        OBSERVATIONS["scalar_boundary_cases"] = dict(eta_zero_checked=True, mu_zero_checked=True,
            dependent_protection_rejected=True, invalid_real_inputs_rejected=True)

    def test_03_multioutput_original_space_convex_oracle(self):
        h = np.array([[1., .15, .4, -.3], [.2, 1., -.2, .5]])
        z = np.array([[-.1, .2], [.3, -.2]])
        frozen = np.array([[.2, -.4], [-.1, .3]])
        targets = np.array([0, 1])
        p, f = np.array([[0., 0., 1., 0.]]), np.array([[.2, 0., 0., 1.]])
        protected = np.vstack((p, f))
        null = np.linalg.svd(protected, full_matrices=True)[2][2:].T
        start = null @ np.linalg.solve(h @ null, np.diag([6., 6.]))
        shape, alpha, budget = start.shape, -math.log(.9), .03

        def loss_gradient(flat):
            u = flat.reshape(shape)
            full = np.column_stack((z+h@u, frozen))
            partition = logsumexp(full, axis=1)
            loss = float(np.sum(partition-full[np.arange(len(full)), targets]))
            shift = np.exp(full[:, :2]-partition[:, None])
            shift[np.arange(len(full)), targets] -= 1.
            return loss, (h.T @ shift).ravel()

        probability = dict(type="ineq", fun=lambda x:alpha-loss_gradient(x)[0],
                           jac=lambda x:-loss_gradient(x)[1])
        equality_all = np.kron(protected, np.eye(2))
        zero_oracle = minimize(lambda x:.5*float(x@x), start.ravel(), jac=lambda x:x,
            method="SLSQP", constraints=[probability, dict(type="eq", fun=lambda x:equality_all@x,
            jac=lambda x:equality_all)], options=dict(ftol=1e-12, maxiter=500))
        self.assertTrue(zero_oracle.success, zero_oracle.message)
        anchor = zero_oracle.x.reshape(shape)
        loss, gradient_flat = loss_gradient(zero_oracle.x)
        gradient = gradient_flat.reshape(shape)
        reduced_u, reduced_g = null.T @ anchor, null.T @ gradient
        mu = max(0., -float(np.sum(reduced_u*reduced_g))/float(np.sum(reduced_g**2)))
        bound = positive_risk_tangent_bound(p, f, anchor, loss, gradient, mu, alpha, budget)
        self.assertTrue(bound.diagnostics["accepted"], bound.diagnostics)
        equality = np.kron(p, np.eye(2))
        positive = minimize(lambda x:.5*float(x@x), anchor.ravel(), jac=lambda x:x,
            method="SLSQP", constraints=[probability,
                dict(type="eq", fun=lambda x:equality@x, jac=lambda x:equality),
                dict(type="ineq", fun=lambda x:budget-.5*float(np.sum((f@x.reshape(shape))**2)),
                     jac=lambda x:-(f.T@(f@x.reshape(shape))).ravel())],
            options=dict(ftol=1e-12, maxiter=500))
        self.assertTrue(positive.success, positive.message)
        optimum = positive.x.reshape(shape)
        optimum_loss, optimum_gradient = loss_gradient(positive.x)
        optimum_risk = .5*float(np.sum((f@optimum)**2))
        self.assertLessEqual(optimum_loss, alpha+2e-11)
        self.assertLessEqual(optimum_risk, budget+2e-11)
        self.assertLess(float(np.linalg.norm(p@optimum)), 1e-10)
        stationarity_columns = np.column_stack((optimum_gradient,
            (f.T@(f@optimum)).ravel(), equality.T))
        multipliers = np.linalg.lstsq(stationarity_columns, -positive.x, rcond=None)[0]
        stationarity = float(np.linalg.norm(positive.x+stationarity_columns@multipliers))
        self.assertGreaterEqual(multipliers[0], 0.)
        self.assertGreaterEqual(multipliers[1], 0.)
        self.assertLess(stationarity, 2e-6)
        energy = .5*float(positive.x@positive.x)
        self.assertLessEqual(bound.diagnostics["dual_lower_bound"], energy+1e-8)
        OBSERVATIONS["multioutput_original_space"] = dict(oracle_energy=energy,
            tangent_lower=bound.diagnostics["dual_lower_bound"], oracle_stationarity=stationarity,
            oracle_probability_multiplier=float(multipliers[0]), oracle_risk_multiplier=float(multipliers[1]),
            tangent_risk_multiplier=bound.diagnostics["risk_multiplier"], oracle_risk=optimum_risk,
            spectral_original_disagreement=bound.diagnostics["spectral_disagreement"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    output = Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    files = [Path(__file__).resolve(), Path(__file__).with_name("positive_risk_tangent_bound.py")]
    before = {path.name:hashlib.sha256(path.read_bytes()).hexdigest() for path in files}
    started, stream = time.monotonic(), io.StringIO()
    tests = unittest.defaultTestLoader.loadTestsFromTestCase(PositiveRiskBoundTests)
    outcome = unittest.TextTestRunner(stream=stream, verbosity=2).run(tests)
    after = {path.name:hashlib.sha256(path.read_bytes()).hexdigest() for path in files}
    receipt = dict(schema="hepta.pft.positive-risk-tangent-bound.tests.v1", tests_run=outcome.testsRun,
        failures=len(outcome.failures), errors=len(outcome.errors), successful=bool(outcome.wasSuccessful() and before==after),
        source_unchanged=before==after, source_sha256=before, observations=OBSERVATIONS,
        synthetic_data_only=True, new_model_forward_calls=0, wall_seconds=time.monotonic()-started)
    (output/"RECEIPT.json").write_text(json.dumps(receipt, indent=2, allow_nan=False)+"\n")
    (output/"TEST_LOG.txt").write_text(stream.getvalue())
    print(stream.getvalue(), end="")
    print(json.dumps({key:receipt[key] for key in ("successful", "tests_run", "failures", "errors", "wall_seconds")}, indent=2))
    raise SystemExit(0 if receipt["successful"] else 1)
