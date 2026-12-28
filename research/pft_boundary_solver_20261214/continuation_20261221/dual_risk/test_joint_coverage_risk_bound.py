"""Small analytic and independent full-space convex joint-risk examples."""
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
from joint_coverage_risk_bound import JointCoverageRisk


OBSERVATIONS = {}


class JointRiskTests(unittest.TestCase):
    def test_01_analytic_normalization_and_relaxed_protection(self):
        rho, alpha, tau = .8, -math.log(.8), .01
        t = math.log(rho/(1.-rho))
        p = np.array([[0., 0., 1.]])
        old = np.sqrt(2)*np.array([[1., 0., 0.], [0., 0., 3.]])
        exposed = np.array([[0., 2., 0.]])
        geometry = JointCoverageRisk(p, old, exposed)
        self.assertLess(float(np.linalg.norm(geometry.covariance-np.diag([1., 4., 9.]))), 1e-13)
        anchor = np.array([[.8*t], [.2*t], [0.]])
        gradient = -.2*np.ones((3, 1))
        parameters = geometry.tangent_parameters(anchor, alpha, gradient, alpha)
        self.assertAlmostEqual(parameters["optimal_nonnegative_mu"], 4*t, places=12)
        bound = geometry.bound(anchor, alpha, gradient, alpha,
                               parameters["optimal_nonnegative_mu"], protection_tolerance=tau)
        self.assertTrue(bound.diagnostics["accepted"])
        self.assertAlmostEqual(bound.diagnostics["joint_dual_lower_bound"], .4*t*t, places=12)
        self.assertAlmostEqual(geometry.risks(anchor)["joint_risk"], .4*t*t, places=12)
        self.assertAlmostEqual(float(bound.equality_multiplier[0, 0]), .8*t, places=12)
        q = np.diag([1., 4., 9.])
        oracles = {}
        for relaxed in (False, True):
            constraints = [dict(type="ineq", fun=lambda x:alpha-np.logaddexp(0., -x.sum()),
                                jac=lambda x:expit(-x.sum())*np.ones(3))]
            if relaxed:
                constraints += [dict(type="ineq", fun=lambda x:np.array([tau-x[2], tau+x[2]]),
                    jac=lambda x:np.array([[0., 0., -1.], [0., 0., 1.]]))]
            else:
                constraints += [dict(type="eq", fun=lambda x:x[2], jac=lambda x:np.array([0., 0., 1.]))]
            result = minimize(lambda x:.5*float(x@q@x), anchor.ravel(), jac=lambda x:q@x,
                method="SLSQP", constraints=constraints, options=dict(ftol=1e-13, maxiter=300))
            self.assertTrue(result.success, result.message)
            exact = .4*(t-tau)**2+4.5*tau*tau if relaxed else .4*t*t
            energy = .5*float(result.x@q@result.x)
            self.assertAlmostEqual(energy, exact, places=10)
            lower = bound.diagnostics["relaxed_protection_joint_lower"] if relaxed else bound.diagnostics["joint_dual_lower_bound"]
            self.assertLessEqual(lower, energy+1e-10)
            oracles[str(relaxed)] = dict(energy=energy, lower=lower, gap=energy-lower)
        OBSERVATIONS["analytic"] = dict(joint_minimum=.4*t*t, mu=parameters["optimal_nonnegative_mu"],
            lower=bound.diagnostics["joint_dual_lower_bound"], oracles=oracles)

    def test_02_multioutput_full_space_convex_oracle(self):
        p = np.array([[0., 0., 0., 1.]])
        old = np.sqrt(3)*np.array([[1., 0., .1, 0.], [0., 1., 0., .2], [0., 0., 0., .5]])
        exposed = np.sqrt(2)*np.array([[.2, .1, 1., 0.], [0., 0., 0., 1.]])
        geometry = JointCoverageRisk(p, old, exposed)
        h = np.array([[1., .15, .4, -.3], [.2, 1., -.2, .5]])
        z, frozen = np.array([[-.1, .2], [.3, -.2]]), np.array([[.2, -.4], [-.1, .3]])
        target, alpha, shape = np.array([0, 1]), -math.log(.9), (4, 2)
        null = np.eye(4)[:, :3]
        start = null@np.linalg.lstsq(h@null, np.diag([6., 6.]), rcond=None)[0]
        covariance = old.T@old/len(old)+exposed.T@exposed/len(exposed)
        equality = np.kron(p, np.eye(2))

        def loss_gradient(flat):
            full = np.column_stack((z+h@flat.reshape(shape), frozen))
            partition = logsumexp(full, axis=1)
            loss = float(np.sum(partition-full[np.arange(2), target]))
            shift = np.exp(full[:, :2]-partition[:, None])
            shift[np.arange(2), target] -= 1.
            return loss, (h.T@shift).ravel()

        def objective(flat):
            u = flat.reshape(shape)
            return .5*float(np.sum(u*(covariance@u)))

        result = minimize(objective, start.ravel(), jac=lambda x:(covariance@x.reshape(shape)).ravel(),
            method="SLSQP", constraints=[dict(type="eq", fun=lambda x:equality@x, jac=lambda x:equality),
                dict(type="ineq", fun=lambda x:alpha-loss_gradient(x)[0], jac=lambda x:-loss_gradient(x)[1])],
            options=dict(ftol=1e-12, maxiter=500))
        self.assertTrue(result.success, result.message)
        loss, gradient_flat = loss_gradient(result.x)
        anchor, gradient = result.x.reshape(shape), gradient_flat.reshape(shape)
        parameters = geometry.tangent_parameters(anchor, loss, gradient, alpha)
        bound = geometry.bound(anchor, loss, gradient, alpha, parameters["optimal_nonnegative_mu"])
        self.assertTrue(bound.diagnostics["accepted"])
        self.assertLessEqual(loss, alpha+1e-10)
        self.assertLess(float(np.linalg.norm(equality@result.x)), 1e-10)
        energy = objective(result.x)
        lower = bound.diagnostics["joint_dual_lower_bound"]
        self.assertLessEqual(lower, energy+1e-8)
        self.assertLess(abs(energy-lower), 3e-7)
        columns = np.column_stack((gradient_flat, equality.T))
        multipliers = np.linalg.lstsq(columns, -(covariance@anchor).ravel(), rcond=None)[0]
        residual = float(np.linalg.norm((covariance@anchor).ravel()+columns@multipliers))
        self.assertGreaterEqual(multipliers[0], 0.)
        self.assertLess(residual, 5e-6)
        OBSERVATIONS["multioutput"] = dict(original_space_energy=energy, lower=lower, gap=energy-lower,
            independent_kkt_residual=residual, independent_mu=float(multipliers[0]),
            analytic_tangent_mu=parameters["optimal_nonnegative_mu"],
            original_spectral_disagreement=bound.diagnostics["original_spectral_disagreement"])

    def test_03_inactive_tangent_and_rejections(self):
        geometry = JointCoverageRisk(np.empty((0, 2)), np.array([[1., 0.]]), np.array([[0., 2.]]))
        u, g = np.zeros((2, 1)), -.5*np.ones((2, 1))
        parameters = geometry.tangent_parameters(u, math.log(2.), g, -math.log(.01))
        self.assertEqual(parameters["optimal_nonnegative_mu"], 0.)
        bound = geometry.bound(u, math.log(2.), g, -math.log(.01), 0.)
        self.assertEqual(bound.diagnostics["joint_dual_lower_bound"], 0.)
        for old, exposed in ((np.array([[1., 0.]]), np.array([[2., 0.]])),
                             (np.array([[float('nan'), 0.]]), np.array([[0., 1.]])),
                             (np.array([[1.+0j, 0.]]), np.array([[0., 1.]]))):
            with self.assertRaises(ValueError):
                JointCoverageRisk(np.empty((0, 2)), old, exposed)
        with self.assertRaises(ValueError):
            geometry.bound(u, math.log(2.), g, 1., -1.)
        OBSERVATIONS["edge_cases"] = dict(inactive_mu_zero=True, singular_covariance_rejected=True,
            complex_and_nonfinite_rejected=True, negative_multiplier_rejected=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    output = Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    if (output/"TEST_RECEIPT.json").exists() or (output/"TEST_LOG.txt").exists():
        raise FileExistsError("fresh test output names required")
    files = [Path(__file__).resolve(), Path(__file__).with_name("joint_coverage_risk_bound.py")]
    before = {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    started, stream = time.monotonic(), io.StringIO()
    outcome = unittest.TextTestRunner(stream=stream, verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(JointRiskTests))
    after = {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    receipt = dict(schema="hepta.pft.joint-coverage-risk-bound.tests.v1", tests_run=outcome.testsRun,
        failures=len(outcome.failures), errors=len(outcome.errors), successful=bool(outcome.wasSuccessful() and before==after),
        source_unchanged=before==after, source_sha256=before, observations=OBSERVATIONS,
        synthetic_data_only=True, new_model_calls=0, wall_seconds=time.monotonic()-started)
    with (output/"TEST_RECEIPT.json").open("x") as stream_out:
        json.dump(receipt, stream_out, indent=2, allow_nan=False); stream_out.write("\n")
    with (output/"TEST_LOG.txt").open("x") as stream_out:
        stream_out.write(stream.getvalue())
    print(stream.getvalue(), end="")
    print(json.dumps({key:receipt[key] for key in ("successful", "tests_run", "failures", "errors", "wall_seconds")}, indent=2))
    raise SystemExit(0 if receipt["successful"] else 1)
