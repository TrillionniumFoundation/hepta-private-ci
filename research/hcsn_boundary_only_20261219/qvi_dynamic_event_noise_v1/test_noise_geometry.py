"""Pure NumPy/unittest checks; no teacher, rollout, torch, or frozen-source edits."""

import unittest
from unittest.mock import patch

import numpy as np

import noise_geometry as geometry


class GeometryTests(unittest.TestCase):
    def setUp(self):
        self.parameters = np.array([[1., 2.], [3., 0.]])
        self.covariances = np.array([[[2., 1.], [1., 2.]], [[4., -1.], [-1., 1.]]])
        self.scales = np.array([2., 5.])

    def test_hand_computed_correlated_gls(self):
        result = geometry.fuse_independent_candidates(self.parameters, self.covariances, self.scales)
        np.testing.assert_allclose(result["parameters"], [1., 1.], atol=1e-14)
        np.testing.assert_allclose(result["covariance"], np.diag([1., .5]), atol=1e-14)
        self.assertEqual(result["condition_diagnostics"]["linear_solves"], 4)

    def test_scale_and_unit_equivariance(self):
        original = geometry.fuse_independent_candidates(self.parameters, self.covariances, self.scales)
        units = np.array([1e7, 1e-6])
        changed = geometry.fuse_independent_candidates(self.parameters * units,
            self.covariances * units[None, :, None] * units[None, None, :], self.scales * units)
        np.testing.assert_allclose(changed["parameters"], original["parameters"] * units, rtol=1e-12)
        np.testing.assert_allclose(changed["covariance"],
            original["covariance"] * units[:, None] * units[None, :], rtol=1e-12, atol=1e-15)
        rescaled = geometry.fuse_independent_candidates(self.parameters, self.covariances, [7., .3])
        np.testing.assert_allclose(rescaled["parameters"], original["parameters"], rtol=1e-12)
        np.testing.assert_allclose(rescaled["covariance"], original["covariance"], rtol=1e-12, atol=1e-15)

    def test_correlated_propagation_by_hand_and_psd(self):
        jacobian = np.array([[1., 2., 0.], [0., -1., 1.]])
        covariance = np.array([[2., 1., .5], [1., 3., -.25], [.5, -.25, 1.]])
        np.testing.assert_allclose(geometry.propagated_covariance(jacobian, covariance), [[18., -7.], [-7., 4.5]])
        np.testing.assert_allclose(geometry.propagated_covariance(jacobian, [2., 3., 1.]), [[14., -6.], [-6., 4.]])
        np.testing.assert_allclose(geometry.propagated_covariance(jacobian, 2.), [[10., -4.], [-4., 4.]])
        np.testing.assert_array_equal(geometry.propagated_covariance(jacobian, 0.), np.zeros((2, 2)))
        np.testing.assert_array_equal(geometry.propagated_covariance(np.eye(2), np.ones((2, 2))), np.ones((2, 2)))

    def test_invalid_propagation_inputs(self):
        for jacobian in ([], [1., 2.], np.empty((2, 0)), [[np.nan]], [[np.inf]], [[1j]]):
            with self.subTest(jacobian=jacobian), self.assertRaises(ValueError):
                geometry.propagated_covariance(jacobian, 1.)
        invalid = (-1., [1.], [1., -1.], [[1., .2], [0., 1.]], [[1., 2.], [2., 1.]],
                   [[1., np.nan], [np.nan, 1.]], np.ones((1, 2, 2)), np.inf)
        for covariance in invalid:
            with self.subTest(covariance=covariance), self.assertRaises(ValueError):
                geometry.propagated_covariance(np.eye(2), covariance)

    def test_invalid_or_singular_fusion_inputs(self):
        invalid = (np.zeros((2, 2)), np.ones((2, 2)), np.diag([1., 1e-18]),
            [[1., .2], [0., 1.]], [[1., 2.], [2., 1.]], [[np.inf, 0.], [0., 1.]])
        for covariance in invalid:
            with self.subTest(covariance=covariance), self.assertRaises(ValueError):
                geometry.fuse_independent_candidates([[1., 2.]], [covariance], [1., 1.])
        invalid_arguments = (([], [], [1.]), ([[1., np.nan]], [np.eye(2)], [1., 1.]),
            (self.parameters, self.covariances[:1], self.scales),
            (self.parameters, self.covariances, [0., 1.]),
            (self.parameters, self.covariances, [1., np.nan]),
            (self.parameters, self.covariances, [1.]))
        for arguments in invalid_arguments:
            with self.subTest(arguments=arguments), self.assertRaises(ValueError):
                geometry.fuse_independent_candidates(*arguments)


class PairwiseTests(unittest.TestCase):
    def setUp(self):
        self.observations = [dict(u=np.zeros((2, 3)), x0=np.ones(3), b0=np.ones(3),
                                  target=np.zeros((2, 2))) for index in range(6)]
        self.bounds = np.tile([0., 1.], (5, 1))

    def candidate(self, value=.5, consistent=True, jacobian=None):
        return {"status": "candidate", "parameters": np.full(5, value),
            "observation_jacobian": np.eye(5, 8) if jacobian is None else jacobian,
            "prefix_consistency_passed": consistent, "wall_seconds": .125,
            "counts": {"scalar_qvi_solves": 3, "model_reverse_calls": 0}}

    def test_disjoint_pair_fusion(self):
        with patch.object(geometry.event_identifier, "identify",
                          side_effect=[self.candidate(.2), self.candidate(.8)]) as identify:
            result = geometry.pairwise_prefix_candidates({}, self.observations[:4], self.bounds, .2)
        self.assertEqual((result["status"], result["candidate_count"], result["accepted_count"]), ("candidate", 2, 2))
        np.testing.assert_allclose(result["parameters"], np.full(5, .5))
        np.testing.assert_allclose(result["covariance"], np.eye(5) * .02)
        self.assertEqual(result["counts"], {"identifier_calls": 2, "covariance_propagations": 2,
            "fusion_calls": 1, "gls_linear_solves": 4, "scalar_qvi_solves": 6, "model_reverse_calls": 0})
        for actual, expected in zip([row for call in identify.call_args_list for row in call.args[1]], self.observations):
            self.assertIs(actual, expected)

    def test_noisy_consistency_diagnostic_and_missing_status_keep_evidence_and_costs(self):
        evidence = {"counts": {"scalar_qvi_solves": 7, "model_reverse_calls": 0}, "wall_seconds": .25}
        failure = geometry.event_identifier.IdentificationRejected("rank", "rank failure", evidence)
        inconsistent = self.candidate(consistent=False)
        missing_status = self.candidate()
        missing_status.pop("status")
        with patch.object(geometry.event_identifier, "identify", side_effect=[failure, inconsistent, missing_status]):
            result = geometry.pairwise_prefix_candidates({}, self.observations, self.bounds, .2)
        self.assertEqual((result["status"], result["accepted_count"], len(result["rejections"])), ("candidate", 1, 2))
        self.assertIs(result["rejections"][0]["identifier_evidence"], evidence)
        self.assertIs(result["groups"][1]["identifier_evidence"], inconsistent)
        self.assertIs(result["rejections"][1]["identifier_evidence"], missing_status)
        self.assertEqual((result["groups"][1]["status"], result["groups"][1]["prefix_consistency_passed"]), ("candidate", False))
        self.assertEqual((result["counts"]["scalar_qvi_solves"], result["identifier_wall_seconds"]), (13, .5))
        np.testing.assert_allclose(result["covariance"], np.eye(5) * .04)

    def test_all_singular_or_malformed_groups_rejected(self):
        for jacobian in (np.zeros((5, 8)), np.eye(5), np.full((5, 8), np.nan)):
            with self.subTest(jacobian=jacobian), patch.object(geometry.event_identifier, "identify",
                                                             return_value=self.candidate(jacobian=jacobian)):
                result = geometry.pairwise_prefix_candidates({}, self.observations[:4], self.bounds, .2)
            self.assertEqual((result["status"], result["accepted_count"], len(result["rejections"])), ("rejected", 0, 2))
            self.assertIsNone(result["parameters"])
            self.assertIsNone(result["covariance"])
            self.assertEqual(result["counts"]["fusion_calls"], 0)

    def test_real_identifier_rejections_keep_zero_reverse_counts(self):
        result = geometry.pairwise_prefix_candidates({}, self.observations[:4], self.bounds, .2)
        self.assertEqual([group["code"] for group in result["rejections"]], ["known_payload_fields"] * 2)
        self.assertEqual(result["counts"]["identifier_calls"], 2)
        self.assertEqual(result["counts"]["model_reverse_calls"], 0)

    def test_fused_bounds_rejection_without_clipping(self):
        candidates = [self.candidate(), self.candidate()]
        for candidate, coordinates, block in zip(candidates, ([1., 0.], [1., 1.]),
                                                 ([[2., 1.], [1., 2.]], [[4., -1.], [-1., 1.]])):
            covariance = np.eye(5)
            covariance[:2, :2] = block
            candidate["parameters"][:2] = coordinates
            candidate["observation_jacobian"][:, :5] = np.linalg.cholesky(covariance) / .2
        with patch.object(geometry.event_identifier, "identify", side_effect=candidates):
            result = geometry.pairwise_prefix_candidates({}, self.observations[:4], self.bounds, .2)
        self.assertEqual((result["status"], result["code"], result["accepted_count"]), ("rejected", "fusion_rejected", 2))
        self.assertIsNone(result["parameters"])
        self.assertIsNone(result["covariance"])
        self.assertEqual(result["counts"]["gls_linear_solves"], 4)
        np.testing.assert_allclose(result["rejections"][-1]["fusion_evidence"]["parameters"][:2], [4 / 3, 2 / 3])

    def test_fusion_overflow_keeps_attempted_solve_costs(self):
        with patch.object(geometry.event_identifier, "identify", return_value=self.candidate()):
            result = geometry.pairwise_prefix_candidates({}, self.observations[:4], self.bounds, 1e-154)
        self.assertEqual((result["status"], result["accepted_count"]), ("rejected", 2))
        self.assertEqual(result["counts"]["gls_linear_solves"], 2)
        self.assertEqual(result["counts"]["scalar_qvi_solves"], 6)

    def test_out_of_bounds_groups_rejected_before_propagation(self):
        with patch.object(geometry.event_identifier, "identify", return_value=self.candidate(1.1)):
            result = geometry.pairwise_prefix_candidates({}, self.observations[:4], self.bounds, .2)
        self.assertEqual((result["status"], result["accepted_count"]), ("rejected", 0))
        self.assertEqual(result["counts"]["scalar_qvi_solves"], 6)
        self.assertEqual(result["counts"]["covariance_propagations"], 0)

    def test_sixty_four_trajectory_limit_is_inclusive(self):
        observations = [dict(self.observations[0]) for index in range(64)]
        with patch.object(geometry.event_identifier, "identify", return_value=self.candidate()):
            result = geometry.pairwise_prefix_candidates({}, observations, self.bounds, .2)
        self.assertEqual((result["candidate_count"], result["accepted_count"]), (32, 32))
        np.testing.assert_allclose(result["covariance"], np.eye(5) * .04 / 32)

    def test_input_contract_before_identifier_calls(self):
        extra = dict(self.observations[0], teacher_parameters=[1.])
        with patch.object(geometry.event_identifier, "identify") as identify:
            for count in (0, 2, 3, 5, 66):
                with self.subTest(count=count), self.assertRaises(ValueError):
                    geometry.pairwise_prefix_candidates({}, (self.observations * 11)[:count], self.bounds, .1)
            for noise in (0., -1., np.nan, np.inf, [1.], 1e-200, 1e200):
                with self.subTest(noise=noise), self.assertRaises(ValueError):
                    geometry.pairwise_prefix_candidates({}, self.observations[:4], self.bounds, noise)
            with self.assertRaises(ValueError):
                geometry.pairwise_prefix_candidates({}, [extra] + self.observations[:3], self.bounds, .1)
            identify.assert_not_called()


if __name__ == "__main__":
    unittest.main()
