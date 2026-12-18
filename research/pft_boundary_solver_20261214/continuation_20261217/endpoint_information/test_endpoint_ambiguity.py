import random
import unittest
from fractions import Fraction as F

from endpoint_ambiguity import ExactEndpointSet, dot


def frobenius_squared(weights, prior):
    return sum((sum(((a - b) ** 2 for a, b in zip(x, y)), F())
                for x, y in zip(weights, prior)), F())


class EndpointAmbiguityTests(unittest.TestCase):
    def test_one_endpoint_exact_ball(self):
        model = ExactEndpointSet([[1, 0]], [[2]], [[0, 0]], 13)
        self.assertEqual(model.minimum_norm_squared, 4)
        self.assertEqual(model.free_budget_squared, 9)
        self.assertEqual(model.query([3, 4])["center"], [6])
        self.assertEqual(model.query([3, 4])["radius_squared"], 144)
        self.assertEqual(model.query([3, 0])["radius_squared"], 0)
        for b in (F(-3), F(3)):
            self.assertEqual((2 * 3 + b * 4 - 6) ** 2, 144)

    def test_dense_projection_and_multitarget_budget(self):
        model = ExactEndpointSet([[1, 1]], [[2, 4]], [[0, 0], [0, 0]], 15)
        self.assertEqual(model.center, [[1, 1], [2, 2]])
        self.assertEqual(model.minimum_norm_squared, 10)
        self.assertEqual(model.query([1, -1])["radius_squared"], 10)
        self.assertEqual(model.query([3, 3])["radius_squared"], 0)
        self.assertEqual(model.null_projection([2, 0]), [1, -1])

    def test_empty_observations_and_zero_budget(self):
        model = ExactEndpointSet([], [], [[3, 4]], 0)
        self.assertEqual(model.rank, 0)
        self.assertEqual(model.query([1, 2])["center"], [11])
        self.assertEqual(model.query([1, 2])["radius_squared"], 0)
        self.assertIsNone(model.rational_counterpair([1, 2]))
        free = ExactEndpointSet([], [], [[3, 4]], 5)
        self.assertEqual(free.query([1, 2])["radius_squared"], 25)

    def test_dependent_observations_and_nonordered_pivots(self):
        features = [[0, 0, 2], [3, 0, 1], [0, 4, 2], [3, 4, 3]]
        targets = [[6], [6], [14], [20]]
        model = ExactEndpointSet(features, targets, [[0, 0, 0]], 20)
        self.assertEqual(model.rank, 3)
        self.assertEqual(model.center, [[1, 2, 3]])
        self.assertEqual(model.minimum_norm_squared, 14)
        self.assertEqual(model.query([9, -4, 7])["radius_squared"], 0)
        altered = targets[:-1] + [[21]]
        with self.assertRaisesRegex(ValueError, "inconsistent"):
            ExactEndpointSet(features, altered, [[0, 0, 0]], 100)

    def test_prior_and_redundant_zero_rows(self):
        model = ExactEndpointSet([[1, 1], [0, 0], [2, 2]],
                                 [[3], [0], [6]], [[1, 0]], 4)
        self.assertEqual(model.center, [[2, 1]])
        self.assertEqual(model.minimum_norm_squared, 2)
        with self.assertRaisesRegex(ValueError, "inconsistent"):
            ExactEndpointSet([[0, 0]], [[1]], [[0, 0]], 100)

    def test_budget_and_type_validation(self):
        with self.assertRaisesRegex(ValueError, "norm budget"):
            ExactEndpointSet([[1]], [[2]], [[0]], 3)
        for value in (True, 1.0):
            with self.assertRaises(TypeError):
                ExactEndpointSet([[value]], [[1]], [[0]], 1)
        for args in (([[1]], [], [[0]], 1),
                     ([[1, 2]], [[1]], [[0]], 1),
                     ([[1]], [[1, 2]], [[0]], 1),
                     ([], [], [[0]], -1)):
            with self.assertRaises(ValueError):
                ExactEndpointSet(*args)

    def test_incremental_exact_information_identity(self):
        old = ExactEndpointSet([[1, 1, 0]], [[2, 1]],
                               [[0, 0, 0], [0, 0, 0]], 20)
        query, target, probe = [1, 0, 1], [3, -1], [2, 3, 4]
        innovation = [a - b for a, b in zip(target, old.query(query)["center"])]
        z = old.null_projection(query)
        distance = dot(z, z)
        updated = ExactEndpointSet(old.features + [query], old.targets + [target],
                                   old.prior, 20)
        expected = [[old.center[a][j] + innovation[a] * z[j] / distance
                     for j in range(old.width)] for a in range(old.outputs)]
        self.assertEqual(updated.center, expected)
        self.assertEqual(updated.minimum_norm_squared - old.minimum_norm_squared,
                         dot(innovation, innovation) / distance)
        old_distance = old.query(probe)["squared_distance_to_observed_span"]
        new_distance = updated.query(probe)["squared_distance_to_observed_span"]
        self.assertEqual(new_distance,
                         old_distance - dot(probe, z) ** 2 / distance)
        self.assertLessEqual(updated.query(probe)["radius_squared"],
                             old.query(probe)["radius_squared"])

    def test_exact_counterpairs_and_projector_for_120_generated_cases(self):
        rng = random.Random(66428)
        for _ in range(120):
            width, outputs = rng.randint(1, 6), rng.randint(1, 3)
            true = [[F(rng.randint(-3, 3)) for _ in range(width)]
                    for _ in range(outputs)]
            prior = [[F(rng.randint(-2, 2)) for _ in range(width)]
                     for _ in range(outputs)]
            features = [[F(rng.randint(-2, 2)) for _ in range(width)]
                        for _ in range(rng.randint(0, width + 2))]
            targets = [[dot(w, h) for w in true] for h in features]
            budget = frobenius_squared(true, prior) + F(1, 3)
            model = ExactEndpointSet(features, targets, prior, budget)
            h = [F(rng.randint(-3, 3)) for _ in range(width)]
            result = model.query(h)
            z = result["null_projection"]
            self.assertEqual(model.null_projection(z), z)
            self.assertTrue(all(dot(row, z) == 0 for row in features))
            actual_deviation = [dot(w, h) - p
                                for w, p in zip(true, result["center"])]
            self.assertLessEqual(dot(actual_deviation, actual_deviation),
                                 result["radius_squared"])
            pair = model.rational_counterpair(h)
            if result["radius_squared"]:
                self.assertIsNotNone(pair)
                self.assertGreater(pair["separation_first_output"], 0)
                for candidate in (pair["plus"], pair["minus"]):
                    self.assertLessEqual(frobenius_squared(candidate, prior), budget)
                    self.assertEqual([[dot(w, row) for w in candidate]
                                      for row in features], targets)
                self.assertEqual(dot(pair["plus"][0], h) - dot(pair["minus"][0], h),
                                 pair["separation_first_output"])
            else:
                self.assertIsNone(pair)


if __name__ == "__main__":
    unittest.main()
