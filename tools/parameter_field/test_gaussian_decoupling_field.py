"""Independent equation, integration, direct-fit and cold-artifact checks."""

import json
import subprocess
import sys
import unittest

import numpy as np
from numpy.polynomial.hermite import hermgauss

from gaussian_decoupling_field import GaussianField, fit_readout


def example():
    return GaussianField(
        [[-0.7, 0.4], [0.2, -0.6], [0.9, 0.8], [0.4, 0.1]],
        [1.0, 2.0, 0.7, 0.0], [[0.2, 0.7], [1.1, -0.3], [-0.5, 1.2], [9, 9]],
        ell2=0.8, sigma=0.6, nu=0.7, horizon=1.2)


class GaussianFieldTests(unittest.TestCase):
    def test_heat_integral_independent_of_closed_convolution(self):
        field = example()
        nodes, weights = hermgauss(28)
        grid = np.array([(a, b) for a in nodes for b in nodes])
        joint = np.array([a * b / np.pi for a in weights for b in weights])
        mass = field.masses / sum(field.masses)
        points = np.array([[0.1, -0.2], [1.4, -0.9]])
        for t in (0.0, 0.7, 1.2):
            actual = field.evaluate(t, points)
            for index, x in enumerate(points):
                end = x + np.sqrt(2 * field.sigma**2 * (field.horizon - t)) * grid
                delta = end[:, None, :] - field.centers[None, :, :]
                terminal_basis = np.exp(-np.sum(delta * delta, axis=2) / (2 * field.ell2))
                terminal_h = terminal_basis @ mass
                denominator = joint @ terminal_h
                numerator = joint @ ((terminal_basis * mass) @ field.readout)
                np.testing.assert_allclose(actual['semantic_u'][index], numerator / denominator,
                                           atol=2e-12, rtol=2e-12)
                self.assertAlmostEqual(actual['potential'][index],
                                       -field.lam * np.log(denominator), places=11)

    def test_backward_equations_hjb_and_noise_fields(self):
        field = example()
        x = np.array([[0.3, -0.1], [-0.8, 0.6]])
        t, step, second = 0.4, 2e-5, 2e-4
        base = field.evaluate(t, x)
        dt = {key: (field.evaluate(t + step, x)[key] - field.evaluate(t - step, x)[key]) /
              (2 * step) for key in ('potential', 'control_u', 'semantic_u')}
        jac, lap = {}, {}
        for key in dt:
            jac[key] = np.zeros(base[key].shape + (2,))
            lap[key] = np.zeros_like(base[key])
        for d in range(2):
            shift = np.zeros_like(x)
            shift[:, d] = step
            plus, minus = field.evaluate(t, x + shift), field.evaluate(t, x - shift)
            for key in dt:
                jac[key][..., d] = (plus[key] - minus[key]) / (2 * step)
            shift[:, d] = second
            plus, minus = field.evaluate(t, x + shift), field.evaluate(t, x - shift)
            for key in dt:
                lap[key] += (plus[key] - 2 * base[key] + minus[key]) / second**2
        for key in ('control_u', 'semantic_u'):
            residual = dt[key] + 0.5 * field.sigma**2 * lap[key] + np.einsum(
                'nmd,nd->nm', jac[key], base['drift'])
            np.testing.assert_allclose(residual, 0, atol=2e-7)
        hjb = dt['potential'] + 0.5 * field.sigma**2 * lap['potential'] - (
            field.nu / 2) * np.sum(jac['potential']**2, axis=1)
        np.testing.assert_allclose(hjb, 0, atol=2e-7)
        noise = field.noise_fields(t, x)
        np.testing.assert_allclose(noise['control_z'], field.sigma * jac['control_u'],
                                   atol=2e-10, rtol=2e-9)
        np.testing.assert_allclose(noise['semantic_z'], field.sigma * jac['semantic_u'],
                                   atol=2e-10, rtol=2e-9)

    def test_direct_weighted_fit_matches_independent_normal_equations(self):
        rng = np.random.default_rng(912)
        field = example()
        x, y = rng.normal(size=(25, 2)), rng.normal(size=(25, 2))
        weights, ridge = rng.uniform(0.1, 2, 25), 0.003
        fitted, report = fit_readout(field, x, y, ridge, sample_weights=weights)
        phi = field.features(0, x)
        w = weights / sum(weights)
        expected = np.linalg.solve(phi.T @ (w[:, None] * phi) + ridge * np.eye(4),
                                   phi.T @ (w[:, None] * y) + ridge * field.readout)
        np.testing.assert_allclose(fitted.readout, expected, rtol=2e-12, atol=2e-12)
        self.assertLess(report['reduced_stationarity_l2'], 1e-12)
        self.assertEqual(report['neural_backward_calls'], 0)

    def test_declared_protection_and_full_rank_freeze(self):
        rng = np.random.default_rng(91)
        field = example()
        protected = np.array([[0.1, -0.2]])
        x, y = rng.normal(size=(20, 2)), rng.normal(size=(20, 2))
        fitted, report = fit_readout(field, x, y, 1e-3, protected_inputs=protected)
        np.testing.assert_allclose(fitted.evaluate(0, protected)['semantic_u'],
                                   field.evaluate(0, protected)['semantic_u'], atol=2e-14)
        self.assertLess(report['protected_semantic_max_abs_change'], 2e-14)
        active = GaussianField(field.centers[:3], field.masses[:3], field.readout[:3],
                               field.ell2, field.sigma, field.nu, field.horizon)
        frozen, report = fit_readout(active, x, y, 1e-3, protected_inputs=active.centers)
        np.testing.assert_array_equal(frozen.readout, active.readout)
        self.assertEqual(report['free_basis_dimension'], 0)

    def test_cold_artifact_and_numeric_rejections(self):
        field = example()
        payload = field.to_json()
        code = ('import json,sys; from gaussian_decoupling_field import GaussianField; '
                'f=GaussianField.from_json(sys.stdin.read()); '
                'print(json.dumps({k:v.tolist() for k,v in '
                'f.evaluate(0.2,[[0.3,0.4]]).items()},sort_keys=True))')
        output = subprocess.run([sys.executable, '-B', '-c', code], input=payload, text=True,
                                capture_output=True, check=True).stdout
        expected = {k: v.tolist() for k, v in field.evaluate(0.2, [[0.3, 0.4]]).items()}
        self.assertEqual(json.loads(output), expected)
        self.assertEqual(GaussianField.from_json(payload).to_json(), payload)
        for bad in (payload.replace('"nu":0.7', '"nu":true'),
                    payload.replace('"nu":0.7', '"nu":NaN'),
                    payload[:-1] + ',"nu":0.7}'):
            with self.assertRaises(ValueError):
                GaussianField.from_json(bad)

    def test_shared_readout_predicts_unfitted_points(self):
        rng = np.random.default_rng(100)
        teacher = example()
        parent = teacher.with_readout(np.zeros_like(teacher.readout))
        train, fresh = rng.normal(size=(80, 2)), rng.normal(size=(23, 2))
        targets = teacher.evaluate(0, train)['semantic_u']
        fitted, _ = fit_readout(parent, train, targets, 1e-14)
        np.testing.assert_allclose(fitted.evaluate(0, fresh)['semantic_u'],
                                   teacher.evaluate(0, fresh)['semantic_u'], atol=2e-10)

    def test_reject_unrepresentable_domains(self):
        field = example()
        for key, value in [('sigma', 1e308), ('sigma', 1e-300), ('nu', False),
                           ('ell2', 0), ('T', -1)]:
            obj = field.to_dict()
            obj[key] = value
            with self.assertRaises(ValueError):
                GaussianField.from_dict(obj)
        for t, x in [(-1, [[0, 0]]), (2, [[0, 0]]), (0, [[1e308, 1e308]])]:
            with self.assertRaises(ValueError):
                field.evaluate(t, x)
        with self.assertRaises(ValueError):
            fit_readout(field, [[0, 0]], [[0, 0]], 0)


if __name__ == '__main__':
    unittest.main()
