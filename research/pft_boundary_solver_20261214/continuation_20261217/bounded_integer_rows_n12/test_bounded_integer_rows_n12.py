"""Independent exact row-oracle checks for the n<=2 constructor."""
from hashlib import sha256
from itertools import product
import json
import unittest
from bounded_integer_rows_n12 import construct_bounded_integer_rows as construct

EXHAUSTIVE_SUMMARY = {}


def moments(features, targets, qword):
    rows = [list(row) + [qword] for row in features]
    d, q = len(rows[0]), len(targets[0])
    g = [[sum(row[i]*row[j] for row in rows) for j in range(d)] for i in range(d)]
    b = [[sum(targets[k][a]*rows[k][j] for k in range(len(rows)))
          for j in range(d)] for a in range(q)]
    return g, b


class BoundedIntegerRowsTests(unittest.TestCase):
    def witness(self, result, g, b, n, qword, mx, ty):
        self.assertEqual(result["status"], "feasible")
        self.assertIs(result["feasible"], True)
        self.assertEqual(len(result["rows"]), n)
        x = [row["features"] for row in result["rows"]]
        y = [row["targets"] for row in result["rows"]]
        self.assertTrue(all(type(v) is int for row in x+y for v in row))
        self.assertTrue(all(abs(row[j]) <= mx[j] for row in x for j in range(len(mx))))
        self.assertTrue(all(abs(row[a]) <= ty[a] for row in y for a in range(len(ty))))
        self.assertEqual(moments(x, y, qword), (g, b))
        self.assertTrue(result["complete_moments_reconstructed"])
        self.assertFalse(result["sample_ids_authenticated"])
        self.assertFalse(result["source_authenticated"])

    def test_single_row_unique(self):
        x, y = [[-2, 0, 3]], [[2, -1]]
        g, b = moments(x, y, 7)
        result = construct(g, b, 1, 7, [2, 0, 3], [2, 1])
        self.witness(result, g, b, 1, 7, [2, 0, 3], [2, 1])
        self.assertEqual(result["rows"], [{"features": x[0], "targets": y[0]}])

    def exhaustive_1d(self, n):
        oracle, explicit_count = set(), 0
        for words in product(range(-2, 3), repeat=2*n):
            x, y = [[v] for v in words[:n]], [[v] for v in words[n:]]
            g, b = moments(x, y, 2)
            oracle.add((g[0][0], g[0][1], b[0][0], b[0][1]))
            explicit_count += 1
        tested, accepted = 0, 0
        for key in product(range(4*n+1), range(-4*n, 4*n+1),
                           range(-4*n, 4*n+1), range(-4*n, 4*n+1)):
            gxx, gxb, bxf, bxb = key
            g, b = [[gxx, gxb], [gxb, 4*n]], [[bxf, bxb]]
            result = construct(g, b, n, 2, [2], [2])
            if result["feasible"] != (key in oracle):
                self.fail("oracle mismatch n="+str(n)+" key="+repr(key)+repr(result))
            if result["feasible"]:
                self.witness(result, g, b, n, 2, [2], [2])
                accepted += 1
            tested += 1
        self.assertEqual(explicit_count, 5**(2*n))
        self.assertEqual(tested, {1: 3645, 2: 44217}[n])
        self.assertEqual(accepted, len(oracle))
        EXHAUSTIVE_SUMMARY["n"+str(n)+"_1d"] = {
            "Q": 2, "M": 2, "T": 2, "explicit_ordered_row_sets": explicit_count,
            "candidate_moments": tested, "feasible_moments": accepted,
            "infeasible_moments": tested-accepted,
            "oracle_sha256": sha256(json.dumps(sorted(oracle)).encode()).hexdigest()}

    def test_exhaustive_1d_n1_candidate_box(self):
        self.exhaustive_1d(1)

    def test_exhaustive_1d_n2_candidate_box(self):
        self.exhaustive_1d(2)

    def test_exhaustive_2d_explicit_row_pairs(self):
        count = 0
        for a, b, c, d, e, f in product(range(-1, 2), repeat=6):
            g, rhs = moments([[a, b], [c, d]], [[e], [f]], 3)
            self.witness(construct(g, rhs, 2, 3, [1, 1], [1]),
                         g, rhs, 2, 3, [1, 1], [1])
            count += 1
        self.assertEqual(count, 729)
        EXHAUSTIVE_SUMMARY["n2_2d_explicit_ordered_row_pairs"] = count

    def test_two_dimensional_multi_target_global_swap(self):
        x, y = [[-1, 2], [2, -1]], [[2, 0], [1, -2]]
        g, b = moments(x, y, 3)
        result = construct(g, b, 2, 3, [2, 2], [2, 2])
        self.witness(result, g, b, 2, 3, [2, 2], [2, 2])
        self.assertEqual(result["construction"]["feature_difference"], [3, -3])
        self.assertEqual(result["rows"], [{"features": x[1], "targets": y[1]},
                                         {"features": x[0], "targets": y[0]}])

    def test_zero_first_difference_later_anchor(self):
        g, b = moments([[1, 2], [1, -2]], [[-2, 1], [1, 2]], 2)
        result = construct(g, b, 2, 2, [1, 2], [2, 2])
        self.witness(result, g, b, 2, 2, [1, 2], [2, 2])
        self.assertEqual(result["construction"]["positive_anchor_index"], 1)

    def test_identical_features_negative_odd_balanced_targets(self):
        g, b = moments([[-1, 2], [-1, 2]], [[-2, 1], [-1, 2]], 2)
        result = construct(g, b, 2, 2, [1, 2], [2, 2])
        self.witness(result, g, b, 2, 2, [1, 2], [2, 2])
        self.assertEqual(result["rows"][0]["targets"], [-2, 1])
        self.assertEqual(result["rows"][1]["targets"], [-1, 2])
        self.assertEqual(result["construction"]["feature_difference"], [0, 0])

    def test_identical_features_rhs_and_bound_rejections(self):
        g = [[2, 4], [4, 8]]
        self.assertEqual(construct(g, [[1, 0]], 2, 2, [1], [2])["reason"],
                         "target_rhs_mismatch")
        self.assertEqual(construct(g, [[5, 10]], 2, 2, [1], [2])["reason"],
                         "target_magnitude_bound")

    def test_2d_feature_outer_product_counterexamples(self):
        cases = [
            ([[2, 0, 0], [0, 2, 0], [0, 0, 8]],
             "feature_difference_outer_product_mismatch"),
            ([[0, 1, 0], [1, 0, 0], [0, 0, 8]],
             "feature_difference_missing_positive_diagonal"),
            ([[8, 1, 0], [1, 1, 0], [0, 0, 8]],
             "feature_difference_not_integer"),
            ([[-1, 0, 0], [0, 0, 0], [0, 0, 8]],
             "feature_difference_negative_diagonal")]
        for g, reason in cases:
            result = construct(g, [[0, 0, 0]], 2, 2, [2, 2], [2])
            self.assertFalse(result["feasible"])
            self.assertEqual(result["reason"], reason)

    def test_square_target_divisibility_parity_and_bounds(self):
        cases = [
            ([[1, 0], [0, 8]], [[0, 0]], "feature_difference_not_square"),
            ([[8, 0], [0, 8]], [[1, 0]], "target_difference_not_integer"),
            ([[2, 0], [0, 8]], [[1, 0]], "target_row_not_integer"),
            ([[2, 0], [0, 8]], [[6, 0]], "target_magnitude_bound"),
            ([[18, 0], [0, 8]], [[0, 0]], "feature_magnitude_bound")]
        for g, b, reason in cases:
            result = construct(g, b, 2, 2, [2], [2])
            self.assertFalse(result["feasible"])
            self.assertEqual(result["reason"], reason)

    def test_2d_target_difference_joint_coupling(self):
        g, _ = moments([[1, 1], [-1, -1]], [[0], [0]], 2)
        result = construct(g, [[2, 0, 0]], 2, 2, [1, 1], [2])
        self.assertFalse(result["feasible"])
        self.assertEqual(result["reason"], "target_difference_vector_mismatch")

    def test_coordinate_specific_zero_bounds(self):
        g, b = moments([[0, 2], [0, -2]], [[2, 0], [-1, 0]], 2)
        result = construct(g, b, 2, 2, [0, 2], [2, 0])
        self.witness(result, g, b, 2, 2, [0, 2], [2, 0])
        b[1][-1] = 2
        self.assertFalse(construct(g, b, 2, 2, [0, 2], [2, 0])["feasible"])

    def test_bias_only_and_no_targets(self):
        for g, b, n, mx, ty in [
            ([[8]], [[6], [-2]], 2, [], [2, 1]),
            ([[4]], [[6]], 1, [], [3])]:
            self.witness(construct(g, b, n, 2, mx, ty), g, b, n, 2, mx, ty)
        g, b = moments([[2], [-1]], [[], []], 2)
        self.witness(construct(g, b, 2, 2, [2], []), g, b, 2, 2, [2], [])

    def test_large_exact_integers(self):
        qword, mx, ty = 1 << 256, 1 << 128, 1 << 80
        g, b = moments([[mx], [-mx+1]], [[ty], [-ty]], qword)
        self.witness(construct(g, b, 2, qword, [mx], [ty]),
                     g, b, 2, qword, [mx], [ty])

    def test_n_greater_than_two_unsupported(self):
        result = construct([[1, 0], [0, 1]], [[0, 0]], 3, 1, [2], [2])
        self.assertEqual(result["status"], "unsupported")
        self.assertIsNone(result["feasible"])
        self.assertNotIn("rows", result)

    def test_malformed_inputs(self):
        for args, error in [
            (([[1.0]], [], 1, 1, [], []), TypeError),
            (([[1]], [], True, 1, [], []), TypeError),
            (([[1]], [], 0, 1, [], []), ValueError),
            (([[1]], [], 1, 0, [], []), ValueError),
            (([[1, 0], [0, 1]], [], 1, 1, [-1], []), ValueError),
            (([[1]], [[0, 1]], 1, 1, [], [1]), ValueError)]:
            with self.assertRaises(error):
                construct(*args)


if __name__ == "__main__":
    unittest.main(verbosity=2)
