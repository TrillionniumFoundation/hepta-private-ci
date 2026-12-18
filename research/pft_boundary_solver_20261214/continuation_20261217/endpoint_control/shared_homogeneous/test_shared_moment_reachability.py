"""Independent paired-row and exact small-matrix tests; standard library only."""
from collections import Counter
from fractions import Fraction as Q
from itertools import combinations, permutations, product
import random
import unittest

from shared_moment_reachability import (
    MomentAssumptionError, SharedMoments, diagnose_reachability,
    empty_moments, moments_from_rows,
)

TEST_EVIDENCE = {}
CONTRACT = "shared-linear:one-coordinate-system:v1"


def moments(x, y, contract=CONTRACT):
    return moments_from_rows(x, y, coordinate_contract=contract)


def direct_apply(matrix, vector):
    return tuple(sum((a * b for a, b in zip(row, vector)), Q(0))
                 for row in matrix)


def leibniz_det(matrix):
    n = len(matrix)
    total = Q(0)
    for permutation in permutations(range(n)):
        inversions = sum(permutation[i] > permutation[j]
                         for i in range(n) for j in range(i + 1, n))
        term = Q(-1 if inversions % 2 else 1)
        for i, j in enumerate(permutation):
            term *= matrix[i][j]
        total += term
    return total


def determinant_of_two_columns(rows):
    return rows[0][0] * rows[1][1] - rows[1][0] * rows[0][1]


def independent_2x2_oracle(x, y):
    """Uses raw column determinants and row-space minors, not S/B/e or RREF."""
    def rank(rows):
        if not any(value for row in rows for value in row):
            return 0
        return 2 if determinant_of_two_columns(rows) else 1
    rx, ry = rank(x), rank(y)
    if rx != ry:
        return False
    if rx == 0:
        return True
    if rx == 2:
        return determinant_of_two_columns(x) * determinant_of_two_columns(y) > 0
    row_space_vectors = [(x[0][i], x[1][i]) for i in range(2)]
    row_space_vectors += [(y[0][i], y[1][i]) for i in range(2)]
    return all(a[0] * b[1] - a[1] * b[0] == 0
               for a, b in combinations(row_space_vectors, 2))


class SharedMomentReachabilityTests(unittest.TestCase):
    def verify_witness(self, decision, x, y):
        self.assertEqual(decision.status, "reachable")
        self.assertIsNotNone(decision.endpoint_map)
        self.assertGreater(leibniz_det(decision.endpoint_map), 0)
        for xr, yr in zip(x, y):
            self.assertEqual(direct_apply(decision.endpoint_map, xr), tuple(yr))
        self.assertEqual(decision.residual_squared, 0)

    def test_zero_rank_and_empty_merge_identity(self):
        zero = moments([(0, 0), (0, 0)], [(0, 0), (0, 0)])
        result = diagnose_reachability(zero)
        self.verify_witness(result, [(0, 0)], [(0, 0)])
        self.assertEqual((result.rank_gram, result.rank_cross), (0, 0))
        self.assertEqual(result.endpoint_map, ((1, 0), (0, 1)))
        identity = empty_moments(2, coordinate_contract=CONTRACT)
        self.assertEqual(identity.merge(zero), zero)
        self.assertEqual(zero.merge(identity), zero)
        self.verify_witness(diagnose_reachability(identity), [], [])
        bad = diagnose_reachability(moments([(0, 0)], [(1, 0)]))
        self.assertEqual(bad.reason, "linear_relations_incompatible")

    def test_same_gram_and_cross_different_target_energy(self):
        x = [(1,), (1,)]
        good, bad = moments(x, [(1,), (1,)]), moments(x, [(0,), (2,)])
        self.assertEqual(good.gram, bad.gram)
        self.assertEqual(good.cross, bad.cross)
        self.assertEqual((good.target_energy, bad.target_energy), (2, 4))
        accepted, rejected = diagnose_reachability(good), diagnose_reachability(bad)
        self.verify_witness(accepted, x, [(1,), (1,)])
        self.assertEqual(rejected.residual_squared, 2)
        self.assertEqual(rejected.reason, "linear_relations_incompatible")
        TEST_EVIDENCE["same_S_B_different_e"] = {
            "gram": [["2"]], "cross": [["2"]], "target_energies": ["2", "4"],
            "residuals": ["0", "2"], "different_verdicts": True}

    def test_full_rank_orientation_reversal(self):
        result = diagnose_reachability(
            moments([(1, 0), (0, 1)], [(1, 0), (0, -1)]))
        self.assertEqual(result.status, "not_reachable")
        self.assertEqual(result.reason, "orientation_reversal")
        self.assertEqual(result.candidate_determinant, -1)
        self.assertEqual(result.residual_squared, 0)

    def test_exact_linear_fit_can_still_collapse_rank(self):
        result = diagnose_reachability(
            moments([(1, 0), (0, 1)], [(1, 0), (1, 0)]))
        self.assertEqual(result.reason, "rank_collapse")
        self.assertEqual((result.rank_gram, result.rank_cross), (2, 1))
        self.assertEqual(result.residual_squared, 0)
        self.assertIsNone(result.endpoint_map)

    def test_rank_deficient_orientation_is_adjustable(self):
        x, y = [(1, 0, 0), (0, 1, 0)], [(1, 0, 0), (0, -1, 0)]
        result = diagnose_reachability(moments(x, y))
        self.verify_witness(result, x, y)
        self.assertTrue(result.orientation_adjusted_on_complement)
        self.assertFalse(result.endpoint_map_unique)
        self.assertEqual(result.endpoint_map, ((1, 0, 0), (0, -1, 0), (0, 0, -1)))

    def test_time_varying_control_does_not_require_single_real_log(self):
        x, y = [(1, 0), (0, 1)], [(-1, 0), (0, -2)]
        result = diagnose_reachability(moments(x, y))
        self.verify_witness(result, x, y)
        self.assertTrue(result.endpoint_map_unique)
        self.assertEqual(result.candidate_determinant, 2)
        self.assertEqual(result.endpoint_map, ((-1, 0), (0, -2)))

    def test_locally_reachable_shards_can_conflict_globally(self):
        a = moments([(1, 0)], [(1, 0)])
        orientation = moments([(0, 1)], [(0, -1)])
        relation = moments([(2, 0)], [(0, 1)])
        for shard in (a, orientation, relation):
            self.assertEqual(diagnose_reachability(shard).status, "reachable")
        self.assertEqual(diagnose_reachability(a.merge(orientation)).reason,
                         "orientation_reversal")
        self.assertEqual(diagnose_reachability(a.merge(relation)).reason,
                         "linear_relations_incompatible")

    def test_nonorthogonal_basis_pseudoinverse_is_exact(self):
        x = [(1, 2, 0), (2, 4, 0), (0, 0, 1)]
        result = diagnose_reachability(moments(x, x))
        self.verify_witness(result, x, x)
        self.assertEqual(result.gram_pseudoinverse, (
            (Q(1, 125), Q(2, 125), 0),
            (Q(2, 125), Q(4, 125), 0), (0, 0, 1)))
        self.assertEqual(result.rank_gram, 2)

    def test_rational_four_dimensional_merge_orders_and_raw_rows(self):
        expected = (
            (Q(2), Q(1, 3), Q(0), Q(-1, 5)),
            (Q(0), Q(3, 2), Q(2, 7), Q(0)),
            (Q(0), Q(0), Q(1), Q(1, 2)),
            (Q(0), Q(0), Q(0), Q(5, 4)))
        x = [tuple(Q(i == j) for j in range(4)) for i in range(4)]
        rng = random.Random(20261217)
        x += [tuple(Q(rng.randint(-3, 3), rng.randint(1, 5)) for _ in range(4))
              for _ in range(18)]
        y = [direct_apply(expected, row) for row in x]
        central = moments(x, y)
        # Independent raw-row verification checks the complete endpoint action,
        # not just an identity restated in terms of the sufficient statistics.
        answer = diagnose_reachability(central)
        self.verify_witness(answer, x, y)
        self.assertEqual(answer.endpoint_map, expected)
        self.assertEqual(central, moments(list(reversed(x)), list(reversed(y))))
        boundaries = (0, 5, 11, 16, 22)
        shards = [moments(x[a:b], y[a:b])
                  for a, b in zip(boundaries, boundaries[1:])]
        unchanged = tuple(shards)
        decisions = 0
        for ordered in permutations(shards):
            a, b, c, d = ordered
            trees = (a.merge(b).merge(c).merge(d),
                     a.merge(b.merge(c.merge(d))),
                     a.merge(b).merge(c.merge(d)))
            for merged in trees:
                self.assertEqual(merged, central)
                result = diagnose_reachability(merged)
                self.assertEqual(result.endpoint_map, expected)
                self.verify_witness(result, x, y)
                decisions += 1
        self.assertEqual(tuple(shards), unchanged)
        self.assertEqual(decisions, 72)
        TEST_EVIDENCE["matrix_shard_merge"] = {
            "dimension": 4, "paired_rows": 22, "shards": 4,
            "shard_sizes": [5, 6, 5, 6], "merge_orders": 24,
            "binary_tree_shapes": 3, "complete_decisions_checked": decisions,
            "raw_row_endpoint_checks_per_decision": 22,
            "known_positive_determinant_map_recovered": True,
            "all_exact_statistics_equal": True, "inputs_unchanged": True}

    def test_all_6561_two_by_two_endpoint_pairs(self):
        vectors = list(product((-1, 0, 1), repeat=2))
        data_sets = list(product(vectors, repeat=2))
        counts = Counter()
        cases = 0
        for x in data_sets:
            for y in data_sets:
                expected = independent_2x2_oracle(x, y)
                result = diagnose_reachability(moments(x, y))
                actual = result.status == "reachable"
                self.assertEqual(actual, expected, (x, y, result.as_dict()))
                if actual:
                    self.verify_witness(result, x, y)
                    counts["reachable"] += 1
                else:
                    self.assertIsNone(result.endpoint_map)
                    counts[result.reason] += 1
                cases += 1
        self.assertEqual(cases, 6561)
        self.assertEqual(dict(counts), {
            "reachable": 1409, "linear_relations_incompatible": 2384,
            "rank_collapse": 1616, "orientation_reversal": 1152})
        TEST_EVIDENCE["exhaustive_2x2"] = {
            "entry_set": [-1, 0, 1], "initial_matrices": 81,
            "target_matrices": 81, "pair_cases": cases,
            "independent_oracle": "raw column determinants and stacked-row 2x2 minors",
            "verdict_counts": dict(counts), "all_raw_endpoint_witnesses_checked": True}

    def test_one_dimensional_homogeneous_sign_constraint(self):
        x = [(1,), (2,)]
        positive = diagnose_reachability(moments(x, [(3,), (6,)]))
        self.verify_witness(positive, x, [(3,), (6,)])
        self.assertEqual(positive.endpoint_map, ((3,),))
        negative = diagnose_reachability(moments(x, [(-3,), (-6,)]))
        self.assertEqual(negative.reason, "orientation_reversal")

    def test_validation_contracts_and_scope(self):
        for x, y in [([(True,)], [(1,)]), ([(1.0,)], [(1,)]),
                     ([(1, 2)], [(1,)]), ([(1,)], [])]:
            with self.assertRaises(ValueError):
                moments(x, y)
        with self.assertRaises(ValueError):
            moments([(1,)], [(1,)], contract=" ")
        left = moments([(1,)], [(2,)])
        before = left
        with self.assertRaises(ValueError):
            left.merge(moments([(1,)], [(2,)], contract="different-coordinates"))
        self.assertEqual(left, before)
        with self.assertRaises(AttributeError):
            left.sample_count = 100
        invalid = [
            SharedMoments(2, 2, CONTRACT, ((-1, 0), (0, 1)), ((0, 0), (0, 0)), 0),
            SharedMoments(2, 1, CONTRACT, ((1, 0), (0, 1)), ((0, 0), (0, 0)), 0),
            SharedMoments(2, 1, CONTRACT, ((1, 0), (0, 0)), ((0, 1), (0, 0)), 1),
            SharedMoments(2, 2, CONTRACT, ((1, 0), (0, 1)), ((1, 0), (0, 1)), 0),
        ]
        for item in invalid:
            with self.assertRaises(MomentAssumptionError):
                diagnose_reachability(item)
        scope = diagnose_reachability(left).as_dict()["scope"]
        for key in ("source_authentication_established", "sample_identity_or_overlap_verified",
                    "historical_weights_recovered", "native_ingress_changed",
                    "general_minimum_energy_computed"):
            self.assertFalse(scope[key])


if __name__ == "__main__":
    unittest.main(verbosity=2)
