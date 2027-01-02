"""Independent finite fixtures for fit, masking, folding and selection semantics."""
import unittest
import numpy as np
from readout_math import gain_fit, fit_heads, predict, losses, common_value, choose


class ReadoutTests(unittest.TestCase):
    def test_exact_quadratic_minimum_including_zero(self):
        p = np.array([[.2, -.4, .9], [.1, .3, -.7]])
        y, lengths = .3*p, np.array([2, 3])
        fit = gain_fit(p, y, lengths)
        self.assertAlmostEqual(fit['gain'], .3)
        self.assertLess(abs(fit['fitted_training_mse']), 1e-16)
        self.assertEqual(gain_fit(p, -y, lengths)['gain'], 0)
        self.assertEqual(gain_fit(p*0, y, lengths)['gain'], 0)

    def test_masked_ridge_and_parameter_folding(self):
        rng = np.random.default_rng(913)
        hidden = rng.normal(size=(8, 3))*.01 + .4
        lengths = np.array([4, 4, 3, 3, 2, 2, 1, 1])
        target = np.tanh(hidden @ np.array([[.1, .2, -.3, .3],
            [.2, -.1, .1, -.3], [-.1, .1, .2, -.1]]))
        heads, report = fit_heads(hidden, target, lengths)
        self.assertEqual(report['ridges'][0]['mask_groups'], 4)
        self.assertLess(float(losses(predict(hidden, heads[0]), target, lengths).mean()), 1e-8)
        changed = target.copy()
        changed[np.arange(4)[None, :] >= lengths[:, None]] = -.95
        other, _ = fit_heads(hidden, changed, lengths)
        for a, b in zip(heads, other):
            np.testing.assert_array_equal(a[0], b[0])
            np.testing.assert_array_equal(a[1], b[1])

    def test_root_and_selector_do_not_use_test(self):
        result = common_value(np.full(64, .07), np.full(64, .001))
        self.assertLess(result['root_absolute_residual'], 1e-14)
        rows = [dict(name='silence', train_retained=True, validation_retained=True,
                     validation={'common_ndu': {'value': -.3}}, test={'value': 100}),
                dict(name='ridge', train_retained=True, validation_retained=True,
                     validation={'common_ndu': {'value': -.2}}, test={'value': -100}),
                dict(name='rejected', train_retained=False, validation_retained=True,
                     validation={'common_ndu': {'value': -.1}})]
        self.assertEqual(choose(rows), 'ridge')
        self.assertIsNone(choose([dict(name='original', train_retained=True,
            validation_retained=False), dict(name='silence', train_retained=False,
            validation_retained=True)]))


if __name__ == '__main__':
    unittest.main()
