"""Independent enclosure checks, exhaustive tiny corners and denominator stress."""
from dataclasses import replace
from fractions import Fraction as F
import random
import unittest

from .arithmetic import Budget, Refusal, bits
from .model import Tree, Model
from .statistics import Dataset, count_shard, global_gap
from .solver import step, inner_gap
from .independent_oracle import all_vertices, dense_component
from .test_independent import small_model, dense
from .interval_statistics import (
    interval_count_shard, check_interval_summary, merge_interval_summaries,
    verify_interval_summary, count_error_bound, interval_global_gap,
    interval_global_gap_exact,
)


def endpoint_oracle(model, counts):
    """Enumerate all complete leaf distributions; no production DP is called."""
    tree = model.tree
    children = {node: row for node, row in enumerate(tree.children) if row}
    floors = {node: tree.deltas[node] for node in tree.internal}
    corners = all_vertices(0, children, floors)
    source = dict(counts)
    result = F(0)
    for j, block in enumerate(model.rows):
        parent = dense_component(0, children,
                                 {node: block[slot] for slot, node in enumerate(tree.internal)})
        gradient = {tree.leaves[token]: -row[j] / parent[tree.leaves[token]]
                    for token, row in source.items()}
        result += min(sum((gradient.get(leaf, F(0)) * value
                           for leaf, value in corner.items()), F(0)) for corner in corners)
    return result


def small_primes(count):
    values, candidate = [], 1009
    while len(values) < count:
        if all(candidate % divisor for divisor in range(2, int(candidate ** .5) + 1)):
            values.append(candidate)
        candidate += 2
    return values


class IntervalStatisticsTests(unittest.TestCase):
    def assert_enclosure(self, model, data, summary, budget):
        reference = dense(model, data)
        true_counts = {token: tuple(row[model.tree.leaves[token]] for row in reference["counts"])
                       for token in sorted({token for _, token, weight in data.rows if weight})}
        low, produced, high = map(dict, (summary.lower, summary.producer.counts, summary.upper))
        self.assertEqual(set(low), set(true_counts))
        self.assertEqual(set(produced), set(true_counts))
        self.assertEqual(set(high), set(true_counts))
        true_error = F(0)
        for token, values in true_counts.items():
            for j, value in enumerate(values):
                self.assertLessEqual(low[token][j], value)
                self.assertLessEqual(value, high[token][j])
                self.assertLessEqual(low[token][j], produced[token][j])
                self.assertLessEqual(produced[token][j], high[token][j])
                true_error += abs(produced[token][j] - value)
        self.assertEqual(sum((sum(row, F(0)) for row in produced.values()), F(0)),
                         reference["raw_total"])
        error = count_error_bound(model, summary, budget)
        self.assertLessEqual(true_error, error)
        actual = interval_global_gap(model, summary, budget)
        if summary.weight:
            oracle_low = max(F(0), -summary.weight - endpoint_oracle(model, summary.lower))
            oracle_high = -summary.weight - endpoint_oracle(model, summary.upper)
            exact = interval_global_gap_exact(model, summary, budget)
            self.assertEqual(exact["raw_lower"], oracle_low)
            self.assertEqual(exact["raw_upper"], oracle_high)
            self.assertLessEqual(actual["raw_lower"], oracle_low)
            self.assertLessEqual(oracle_low, reference["raw_gap"])
            self.assertLessEqual(reference["raw_gap"], oracle_high)
            self.assertLessEqual(oracle_high, actual["raw_upper"])
            self.assertLessEqual(actual["mean_lower"], reference["mean_gap"])
            self.assertLessEqual(reference["mean_gap"], actual["mean_upper"])
        else:
            self.assertEqual(actual["status"], "zero_weight_no_op")
            self.assertIsNone(actual["raw_upper"])
        return actual

    def test_dense_counts_and_gap_corners_at_several_precisions(self):
        rng = random.Random(700103)
        for symmetric in (False, True):
            for precision in (1, 3, 16, 64, 128):
                for case in range(3):
                    with self.subTest(tree=symmetric, precision=precision, case=case):
                        budget = Budget()
                        model = small_model(budget, symmetric)
                        rows = []
                        for _ in range(8):
                            numerator = rng.randrange(8)
                            rows.append(((F(numerator, 7), F(7 - numerator, 7)),
                                         rng.randrange(len(model.tree.leaves)), F(rng.randrange(10), 8)))
                        data = Dataset.build(model, rows, budget)
                        summary = interval_count_shard(model, data, tuple(range(8)), precision, budget)
                        self.assert_enclosure(model, data, summary, budget)

    def test_true_weight_is_independent_of_endpoint_count_mass(self):
        budget = Budget()
        model = small_model(budget, True)
        data = Dataset.build(model, (((F(1, 2), F(1, 2)), 0, F(1)),), budget)
        summary = interval_count_shard(model, data, (0,), 2, budget)
        self.assertEqual(summary.lower, ((0, (F(3, 4), F(0))),))
        self.assertEqual(summary.producer.counts, ((0, (F(1), F(0))),))
        self.assertEqual(summary.upper, ((0, (F(1), F(1, 4))),))
        result = interval_global_gap_exact(model, summary, budget)
        lower_mass = sum(summary.lower[0][1])
        upper_mass = sum(summary.upper[0][1])
        self.assertNotEqual(lower_mass, summary.weight)
        self.assertNotEqual(upper_mass, summary.weight)
        self.assertNotEqual(result["raw_lower"],
                            max(F(0), -lower_mass - endpoint_oracle(model, summary.lower)))
        self.assertNotEqual(result["raw_upper"],
                            -upper_mass - endpoint_oracle(model, summary.upper))
        self.assert_enclosure(model, data, summary, budget)

    def test_largest_remainder_ties_are_deterministic_and_keep_sum_one(self):
        budget = Budget()
        tree = Tree.build(((1, 2), (), ()), (F(1, 8), None, None), (None, 0, 1), budget)
        model = Model.build(tree, (((F(1, 2), F(1, 2)),),) * 3, budget)
        data = Dataset.build(model, (((F(1, 3),) * 3, 0, F(1)),), budget)
        result = interval_count_shard(model, data, (0,), 1, budget)
        self.assertEqual(result.lower, ((0, (F(0),) * 3),))
        self.assertEqual(result.upper, ((0, (F(1, 2),) * 3),))
        self.assertEqual(result.producer.counts, ((0, (F(1, 2), F(1, 2), F(0))),))
        self.assert_enclosure(model, data, result, budget)

    def test_unequal_dyadic_weight_shards_and_empty_shards_merge_exactly(self):
        budget = Budget()
        model = small_model(budget)
        rows = (((F(1), F(0)), 0, F(1)), ((F(0), F(1)), 1, F(9)),
                ((F(1, 3), F(2, 3)), 2, F(7, 8)), ((F(1, 2), F(1, 2)), 1, F(0)),
                ((F(3, 4), F(1, 4)), 1, F(3, 16)))
        data = Dataset.build(model, rows, budget)
        direct = interval_count_shard(model, data, tuple(range(5)), 19, budget)
        shards = [interval_count_shard(model, data, part, 19, budget)
                  for part in ((0,), (4, 1), (3, 2), ())]
        merged = merge_interval_summaries(model, data, tuple(reversed(shards)), budget)
        self.assertEqual(merged, direct)
        self.assertEqual(verify_interval_summary(model, data, merged, budget), direct)
        self.assert_enclosure(model, data, merged, budget)

    def test_refuses_duplicate_missing_mixed_precision_or_other_data(self):
        budget = Budget()
        model = small_model(budget)
        data = Dataset.build(model, (((F(1, 2), F(1, 2)), 0, F(1)),
                                    ((F(1, 2), F(1, 2)), 1, F(9))), budget)
        first = interval_count_shard(model, data, (0,), 12, budget)
        for shards in ((first,), (first, first)):
            with self.assertRaises(Refusal):
                merge_interval_summaries(model, data, shards, budget)
        second = interval_count_shard(model, data, (1,), 13, budget)
        with self.assertRaises(Refusal):
            merge_interval_summaries(model, data, (first, second), budget)
        other = Dataset.build(model, (data.rows[0], (data.rows[1][0], 2, F(9))), budget)
        second = interval_count_shard(model, other, (1,), 12, budget)
        with self.assertRaises(Refusal):
            merge_interval_summaries(model, data, (first, second), budget)
        with self.assertRaises(Refusal):
            interval_count_shard(model, data, (0, 0), 12, budget)

    def test_stale_parent_and_forged_enclosure_are_rejected(self):
        budget = Budget()
        model = small_model(budget)
        data = Dataset.build(model, (((F(1, 2), F(1, 2)), 0, F(1)),), budget)
        result = interval_count_shard(model, data, (0,), 8, budget)
        invalid = replace(result, lower=((0, (F(1), F(1))),))
        with self.assertRaises(Refusal):
            check_interval_summary(model, invalid, budget)
        widened = replace(result, lower=((0, (F(0), F(0))),), upper=((0, (F(1), F(1))),))
        check_interval_summary(model, widened, budget)
        with self.assertRaises(Refusal):
            verify_interval_summary(model, data, widened, budget)
        rows = list(model.rows)
        rows[0] = ((F(2, 3), F(1, 3)), rows[0][1])
        new_model = Model.build(model.tree, rows, budget)
        with self.assertRaises(Refusal):
            interval_global_gap(new_model, result, budget)
        forged_producer = replace(result.producer, counts=((0, (F(1, 3), F(2, 3))),))
        with self.assertRaises(Refusal):
            check_interval_summary(model, replace(widened, producer=forged_producer), budget)

    def test_zero_weights_empty_data_and_exact_grid_have_zero_error(self):
        for rows in ((), (((F(1, 2), F(1, 2)), 0, F(0)),),
                     (((F(1), F(0)), 0, F(3, 4)),)):
            with self.subTest(rows=rows):
                budget = Budget()
                model = small_model(budget)
                data = Dataset.build(model, rows, budget)
                result = interval_count_shard(model, data, tuple(range(len(rows))), 128, budget)
                self.assertEqual(count_error_bound(model, result, budget), F(0))
                self.assertEqual(merge_interval_summaries(model, data, (result,), budget), result)
                self.assert_enclosure(model, data, result, budget)

    def test_new_weight_profile_does_not_change_exact_dataset_profile(self):
        for weight in (F(1, 3), F(1, 1 << 33), F(1 << 64)):
            with self.subTest(weight=weight):
                budget = Budget()
                model = small_model(budget)
                data = Dataset.build(model, (((F(1), F(0)), 0, weight),), budget)
                self.assertEqual(count_shard(model, data, (0,), budget).weight, weight)
                with self.assertRaisesRegex(Refusal, "interval weight"):
                    interval_count_shard(model, data, (0,), 32, budget)
        for weight in (F(1, 1 << 32), F((1 << 64) - 1)):
            budget = Budget()
            model = small_model(budget)
            data = Dataset.build(model, (((F(1), F(0)), 0, weight),), budget)
            self.assertEqual(interval_count_shard(model, data, (0,), 128, budget).weight, weight)

    def test_precision_and_one_cumulative_budget_are_enforced(self):
        budget = Budget()
        model = small_model(budget)
        data = Dataset.build(model, (((F(1, 2), F(1, 2)), 0, F(1)),), budget)
        for precision in (True, 0, -1, 129, F(2)):
            with self.assertRaises(Refusal):
                interval_count_shard(model, data, (0,), precision, budget)
        constrained = Budget(limit=12)
        with self.assertRaisesRegex(Refusal, "operation budget"):
            interval_count_shard(model, data, (0,), 8, constrained)
        self.assertGreater(constrained.operations, constrained.limit)
        with self.assertRaisesRegex(Refusal, "operation budget"):
            interval_count_shard(model, data, (0,), 8, constrained)

    def test_refined_bounds_contain_exact_gap_and_nest(self):
        budget = Budget()
        model = small_model(budget, True)
        data = Dataset.build(model, (((F(2, 7), F(5, 7)), 0, F(7, 4)),
                                    ((F(3, 11), F(8, 11)), 2, F(9, 8))), budget)
        previous = None
        exact = dense(model, data)["raw_gap"]
        for precision in (1, 3, 8, 32, 64, 128):
            summary = interval_count_shard(model, data, (0, 1), precision, budget)
            result = interval_global_gap(model, summary, budget)
            self.assertLessEqual(result["raw_lower"], exact)
            self.assertLessEqual(exact, result["raw_upper"])
            if previous:
                self.assertLessEqual(previous["raw_lower"], result["raw_lower"])
                self.assertLessEqual(result["raw_upper"], previous["raw_upper"])
            previous = result

    def test_producer_drives_existing_step_and_requires_fresh_parent_counts(self):
        budget = Budget()
        model = small_model(budget, True)
        data = Dataset.build(model, (((F(1, 2), F(1, 2)), 0, F(1)),), budget)
        result = interval_count_shard(model, data, (0,), 9, budget)
        candidate, _ = step(model, result.producer, F(1, 2), F(0), budget)
        self.assertEqual(inner_gap(model, result.producer, candidate, F(1, 2), F(0), budget), F(0))
        with self.assertRaises(Refusal):
            interval_global_gap(candidate, result, budget)
        fresh = interval_count_shard(candidate, data, (0,), 9, budget)
        self.assertNotEqual(fresh.parent, result.parent)
        self.assert_enclosure(candidate, data, fresh, budget)

    def test_rounding_before_aggregation_avoids_coprime_count_denominators(self):
        budget = Budget()
        tree = Tree.build(((1, 2), (), ()), (F(1, 8), None, None), (None, 0, 1), budget)
        model = Model.build(tree, (((F(1, 2), F(1, 2)),),) * 2, budget)
        primes = small_primes(512)
        data = Dataset.build(model, tuple(((F(1, p), F(p - 1, p)), 0, F(1)) for p in primes), budget)
        with self.assertRaisesRegex(Refusal, "value bits|temporary bits"):
            count_shard(model, data, tuple(range(512)), Budget())
        result = interval_count_shard(model, data, tuple(range(512)), 64, budget)
        true_first = sum((F(1, p) for p in primes), F(0))
        true_counts = (true_first, F(512) - true_first)
        for j, true_value in enumerate(true_counts):
            self.assertLessEqual(result.lower[0][1][j], true_value)
            self.assertLessEqual(true_value, result.upper[0][1][j])
        self.assertGreater(bits(true_first), 4096)
        self.assertLessEqual(max(bits(v) for counts in (result.lower, result.producer.counts, result.upper)
                                 for _, row in counts for v in row), 74)
        self.assertLessEqual(count_error_bound(model, result, budget), F(2 * 512, 1 << 64))
        self.assertEqual(result.weight, F(512))
        interval_global_gap(model, result, budget)

    def test_directed_tree_rounding_avoids_coprime_gradient_denominators(self):
        budget = Budget()
        internal_count = 255
        node_count = 2 * internal_count + 1
        children = tuple((2 * node + 1, 2 * node + 2) if node < internal_count else ()
                         for node in range(node_count))
        tree = Tree.build(children, tuple(F(1, 16) if row else None for row in children),
                          tuple(None if node < internal_count else node - internal_count
                                for node in range(node_count)), budget)
        rng = random.Random(700107)
        rows = []
        for _ in range(internal_count):
            numerator = rng.randrange((1 << 22) + 1, 3 << 22, 2)
            value = F(numerator, 1 << 24)
            rows.append((value, 1 - value))
        model = Model.build(tree, (tuple(rows),), budget)
        data = Dataset.build(model, tuple(((F(1),), token, F(1)) for token in range(256)), budget)
        exact_counts = count_shard(model, data, tuple(range(256)), budget)
        with self.assertRaisesRegex(Refusal, "value bits|temporary bits"):
            global_gap(model, exact_counts, Budget())
        summary = interval_count_shard(model, data, tuple(range(256)), 64, budget)
        self.assertEqual(count_error_bound(model, summary, budget), F(0))
        actual = interval_global_gap(model, summary, budget)
        # This stress reference uses unrestricted Fraction and full leaf arrays.
        # Tiny tests above independently enumerate every global corner instead.
        child_map = {node: row for node, row in enumerate(children) if row}
        parent = dense_component(0, child_map, dict(enumerate(rows)))
        costs = {node: -F(1) / value for node, value in parent.items()}
        for node in range(internal_count - 1, -1, -1):
            left, right = (costs[child] for child in children[node])
            delta = F(1, 16)
            costs[node] = min(delta * left + (1 - delta) * right,
                              (1 - delta) * left + delta * right)
        exact_gap = -F(256) - costs[0]
        self.assertGreater(bits(exact_gap), 4096)
        self.assertLessEqual(actual["raw_lower"], exact_gap)
        self.assertLessEqual(exact_gap, actual["raw_upper"])
        self.assertLessEqual(actual["raw_upper"] - actual["raw_lower"], F(2 * 9, 1 << 64))
        self.assertEqual(actual["active_internal_nodes"], internal_count)
        self.assertLess(budget.peak_bits, 1024)


if __name__ == "__main__":
    unittest.main()
