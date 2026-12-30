"""Independent finite-observation and storage checks for feature transport."""
import unittest
import numpy as np
from .observable_readout import ObservationMismatchError
from .transported_readout import transport_readout


def center(x):
    return x - x.mean(axis=1, keepdims=True)


def logprob(x):
    x = x - x.max(axis=1, keepdims=True)
    return x - np.log(np.exp(x).sum(axis=1, keepdims=True))


class TransportTests(unittest.TestCase):
    def test_full_rank_change_of_coordinates_and_unseen_rows(self):
        old = np.array([[1., 0.], [0., 1.], [1., -1.]])
        transform = np.array([[2., 1.], [0., .5]])
        field = np.array([[1., 2.], [-2., 1.], [1., -3.]])
        result = transport_readout(old, old @ transform, field)
        expected = np.linalg.solve(transform, field.T).T
        np.testing.assert_allclose(result.field, expected, atol=2e-14)
        unseen = np.array([[3., 7.], [-2., .4]])
        np.testing.assert_allclose(center(unseen @ transform @ result.field.T),
                                   center(unseen @ field.T), atol=3e-14)
        self.assertGreater(result.diagnostics["before_repair_anchor_max_abs_drift"], 1.)

    def test_old_nullspace_fails_after_representation_change(self):
        old, new = np.array([[1., 0.]]), np.array([[1., 1.]])
        base = np.array([[1., 0.], [-1., 0.]])
        proposal = base + np.array([[0., 1.], [0., -1.]])
        np.testing.assert_array_equal(old @ (proposal - base).T, [[0., 0.]])
        self.assertGreater(np.max(np.abs(new @ proposal.T - old @ base.T)), .9)
        result = transport_readout(old, new, base, proposed_field=proposal)
        np.testing.assert_allclose(center(new @ result.field.T), center(old @ base.T), atol=1e-14)

    def test_target_and_anchor_joint_minimum_change(self):
        old, new = np.array([[1., 0., 0.]]), np.array([[1., .5, 0.]])
        target = np.array([[0., 1., 0.]])
        base = np.array([[1., 2., 9.], [-1., -2., 3.]])
        lp = logprob(np.array([[.75, -.75]]))
        result = transport_readout(old, new, base, target_hidden=target,
                                   target_log_probabilities=lp)
        desired = np.vstack((center(old @ base.T), center(lp)))
        np.testing.assert_allclose(center(np.vstack((new, target)) @ result.field.T), desired, atol=1e-14)
        np.testing.assert_array_equal(result.field[:, 2], base[:, 2])
        extra = np.array([[0., 0., 2.], [0., 0., -2.]])
        delta = result.field - base
        self.assertAlmostEqual(float(np.sum((delta + extra)**2)),
                               float(np.sum(delta**2) + np.sum(extra**2)), places=12)

    def test_inconsistent_transport(self):
        old, new = np.eye(2), np.array([[1., 0.], [1., 0.]])
        base = np.array([[1., 0.], [-1., 0.]])
        with self.assertRaises(ObservationMismatchError):
            transport_readout(old, new, base)
        fit = transport_readout(old, new, base, require_consistent=False)
        self.assertFalse(fit.diagnostics["stored_consistent_at_tolerance"])
        self.assertAlmostEqual(fit.diagnostics["stored_anchor_max_abs_residual"], .5)

    def test_width_change_requires_explicit_new_prior(self):
        old = np.eye(2)
        new = np.column_stack((old, np.ones(2)))
        base = np.array([[1., 2.], [-1., -2.]])
        with self.assertRaises(ValueError):
            transport_readout(old, new, base)
        result = transport_readout(old, new, base, proposed_field=np.zeros((2, 3)))
        expected = np.linalg.lstsq(new, old @ base.T, rcond=None)[0].T
        np.testing.assert_allclose(result.field, expected, atol=1e-14)

    def test_stored_f32_checked_separately(self):
        old, new = np.array([[1.]]), np.array([[3.]])
        base = np.array([[1.], [-1.]])
        transport_readout(old, new, base, atol=1e-12, rtol=0.)
        with self.assertRaises(ObservationMismatchError):
            transport_readout(old, new, base, storage_dtype="float32", atol=1e-12, rtol=0.)
        result = transport_readout(old, new, base, storage_dtype="float32",
                                   atol=1e-12, rtol=0., require_consistent=False)
        self.assertFalse(result.diagnostics["stored_consistent_at_tolerance"])
        self.assertEqual(result.field.dtype, np.float32)
        self.assertGreater(result.diagnostics["stored_anchor_max_abs_residual"], 1e-9)

    def test_input_and_gauge_preservation(self):
        old = np.eye(2)
        base = np.array([[8., 2.], [6., -2.]])
        saved = base.copy()
        result = transport_readout(old, old * 2, base)
        np.testing.assert_array_equal(base, saved)
        np.testing.assert_allclose(result.field.mean(axis=0), base.mean(axis=0), atol=1e-15)
        self.assertFalse(result.field.flags.writeable)

    def test_invalid_observations(self):
        old, base = np.eye(2), np.array([[1., 0.], [-1., 0.]])
        invalid = [np.array([[np.nan, 0.], [0., 1.]]), old.astype(complex),
                   np.array([[True, False], [False, True]]), np.empty((0, 2))]
        for new in invalid:
            with self.subTest(new=new), self.assertRaises(ValueError):
                transport_readout(old, new, base)
        with self.assertRaises(ValueError):
            transport_readout(old, old, base, target_hidden=old)
        with self.assertRaises(ValueError):
            transport_readout(old, old, base, target_hidden=old,
                              target_log_probabilities=np.zeros((2, 2)))


if __name__ == "__main__":
    unittest.main()
