"""Independent finite-tree checks: dense corners, direct gradients, raw shards."""
from dataclasses import replace
from fractions import Fraction as F
import random
import unittest

from .arithmetic import Budget, Refusal
from .model import Tree, Model
from .statistics import Dataset, Summary, count_shard, merge_summaries, verify_summary, global_gap
from .independent_oracle import dense_statistics, dense_node_coefficients, enumerate_waterfill
from .solver import solve_row, step, inner_gap, decrease_bound


def small_model(budget, symmetric=False):
    if symmetric:
        tree = Tree.build(((1, 2), (3, 4), (5, 6), (), (), (), ()),
                          (F(1, 20), F(1, 20), F(1, 20), None, None, None, None),
                          (None, None, None, 0, 1, 2, 3), budget)
        rows = (((F(9, 10), F(1, 10)),) * 3,
                ((F(1, 10), F(9, 10)),) * 3)
    else:
        tree = Tree.build(((1, 2), (), (3, 4), (), ()),
                          (F(1, 8), None, F(1, 10), None, None),
                          (None, 0, None, 1, 2), budget)
        rows = (((F(3, 4), F(1, 4)), (F(2, 5), F(3, 5))),
                ((F(1, 3), F(2, 3)), (F(7, 10), F(3, 10))))
    return Model.build(tree, rows, budget)


def dense(model, data):
    tree = model.tree
    children = {node: tuple(row) for node, row in enumerate(tree.children) if row}
    floors = {node: tree.deltas[node] for node in tree.internal}
    components = [{node: block[slot] for slot, node in enumerate(tree.internal)}
                  for block in model.rows]
    return dense_statistics(0, children, floors, components,
                            tuple(row[0] for row in data.rows),
                            tuple(tree.leaves[row[1]] for row in data.rows),
                            tuple(row[2] for row in data.rows))


class IndependentStatisticsTests(unittest.TestCase):
    def assert_dense(self, model, data, summary, budget):
        reference = dense(model, data)
        expected = tuple((token, tuple(row[model.tree.leaves[token]]
                                      for row in reference["counts"]))
                         for token in sorted({row[1] for row in data.rows if row[2]}))
        self.assertEqual(summary.counts, expected)
        self.assertEqual(summary.weight, reference["raw_total"])
        actual = global_gap(model, summary, budget)
        if summary.weight:
            self.assertEqual(actual["raw_gap"], reference["raw_gap"])
            self.assertEqual(actual["mean_gap"], reference["mean_gap"])
        else:
            self.assertEqual(actual["status"], "zero_weight_no_op")
            self.assertIsNone(actual["mean_gap"])

    def test_full_token_responsibility_not_nodewise_remixing(self):
        budget = Budget()
        model = small_model(budget, symmetric=True)
        data = Dataset.build(model, (((F(1, 2), F(1, 2)), 0, F(1)),), budget)
        result = count_shard(model, data, (0,), budget)
        self.assertEqual(result.counts, ((0, (F(81, 82), F(1, 82))),))
        self.assertEqual(sum(model.leaf_probability(j, 0, budget) / 2 for j in range(2)), F(41, 100))
        self.assert_dense(model, data, result, budget)

    def test_unequal_weight_shards_merge_raw_counts(self):
        budget = Budget()
        model = small_model(budget)
        rows = (((F(1), F(0)), 0, F(1)), ((F(0), F(1)), 1, F(9)),
                ((F(1, 4), F(3, 4)), 2, F(3)), ((F(1, 2), F(1, 2)), 1, F(0)),
                ((F(3, 4), F(1, 4)), 1, F(2)))
        data = Dataset.build(model, rows, budget)
        direct = count_shard(model, data, tuple(range(5)), budget)
        shards = [count_shard(model, data, indices, budget) for indices in ((0,), (4, 1), (2, 3), ())]
        merged = merge_summaries(model, data, tuple(reversed(shards)), budget)
        self.assertEqual(merged, direct)
        self.assertEqual(verify_summary(model, data, merged, budget), direct)
        self.assertEqual(dict(merged.counts)[0], (F(1), F(0)))
        self.assert_dense(model, data, merged, budget)

    def test_sparse_gap_matches_exhaustive_dense_vertices(self):
        rng = random.Random(731001)
        for symmetric in (False, True):
            for case in range(12):
                with self.subTest(symmetric=symmetric, case=case):
                    budget = Budget()
                    model = small_model(budget, symmetric)
                    rows = []
                    for _ in range(7):
                        numerator = rng.randrange(6)
                        rows.append(((F(numerator, 5), F(5-numerator, 5)),
                                     rng.randrange(len(model.tree.leaves)), F(rng.randrange(6), 3)))
                    data = Dataset.build(model, rows, budget)
                    summary = count_shard(model, data, tuple(range(len(rows))), budget)
                    self.assert_dense(model, data, summary, budget)

    def test_stale_and_identity_only_counts_are_not_verified(self):
        budget = Budget()
        model = small_model(budget)
        data = Dataset.build(model, (((F(1, 2), F(1, 2)), 0, F(1)),), budget)
        summary = count_shard(model, data, (0,), budget)
        forged = replace(summary, counts=((0, (F(1), F(0))),))
        with self.assertRaises(Refusal):
            verify_summary(model, data, forged, budget)
        rows = list(model.rows)
        rows[0] = ((F(2, 3), F(1, 3)), rows[0][1])
        candidate = Model.build(model.tree, rows, budget)
        with self.assertRaises(Refusal):
            global_gap(candidate, summary, budget)
        fresh = count_shard(candidate, data, (0,), budget)
        self.assertNotEqual(summary.counts, fresh.counts)
        self.assert_dense(candidate, data, fresh, budget)

    def test_duplicate_missing_and_mismatched_dataset_shards(self):
        budget = Budget()
        model = small_model(budget)
        data = Dataset.build(model, (((F(1, 2), F(1, 2)), 0, F(1)),
                                    ((F(1, 2), F(1, 2)), 1, F(9))), budget)
        first = count_shard(model, data, (0,), budget)
        for shards in ((first,), (first, first)):
            with self.assertRaises(Refusal):
                merge_summaries(model, data, shards, budget)
        other = Dataset.build(model, (data.rows[0], (data.rows[1][0], 2, F(9))), budget)
        second = count_shard(model, other, (1,), budget)
        with self.assertRaises(Refusal):
            merge_summaries(model, data, (first, second), budget)

    def test_zero_weight_and_empty_data_are_noops(self):
        for rows in ((), (((F(1, 2), F(1, 2)), 0, F(0)),)):
            budget = Budget()
            model = small_model(budget)
            data = Dataset.build(model, rows, budget)
            summary = count_shard(model, data, tuple(range(len(rows))), budget)
            merged = merge_summaries(model, data, (summary,), budget)
            self.assertEqual(merged.counts, ())
            self.assert_dense(model, data, merged, budget)

    def test_invalid_zero_weight_row_still_validated(self):
        budget = Budget()
        model = small_model(budget)
        for row in (((F(1), F(0)), 99, F(0)),
                    ((F(0), F(0)), 0, F(0)),
                    ((True, F(0)), 0, F(0)),
                    ((F(1), F(0)), 0, F(-1))):
            with self.assertRaises(Refusal):
                Dataset.build(model, (row,), budget)

    def test_cumulative_budget_and_wide_rational_inputs(self):
        budget = Budget(limit=5)
        with self.assertRaises(Refusal):
            small_model(budget)
        budget = Budget()
        model = small_model(budget)
        with self.assertRaises(Refusal):
            Dataset.build(model, (((F(1), F(0)), 0, F(1, 1 << 1024)),), budget)

    def test_four_53bit_nodes_keep_exact_path_value(self):
        budget = Budget()
        children = ((1, 2), (3, 4), (), (5, 6), (), (7, 8), (), (), ())
        tokens = (None, None, 0, None, 1, None, 2, 3, 4)
        delta = F(1, 1 << 54)
        tree = Tree.build(children, tuple(delta if row else None for row in children), tokens, budget)
        q = F((1 << 53)-1, 1 << 53)
        model = Model.build(tree, (((q, 1-q),) * 4,), budget)
        actual = model.leaf_probability(0, 3, budget)
        self.assertEqual(actual, q ** 4)
        self.assertGreater(actual.denominator.bit_length(), 53)
        self.assertNotEqual(actual, F.from_float(float(q) ** 4))


class IndependentSolverTests(unittest.TestCase):
    def test_nonnegative_rows_match_exhaustive_active_sets(self):
        rng = random.Random(812001)
        for width in (2, 3, 4):
            for case in range(15):
                with self.subTest(width=width, case=case):
                    a = tuple(F(rng.randrange(5)) for _ in range(width))
                    old = (F(1, width),) * width
                    ell = tuple(F(rng.randrange(1, 5), 10 * width) for _ in range(width))
                    expected = enumerate_waterfill(a, ell, old)
                    result, multiplier = solve_row(a, ell, old, Budget())
                    self.assertEqual(result, expected)
                    self.assertEqual(sum(result), F(1))
                    if not any(a):
                        self.assertIsNone(multiplier)
                    else:
                        self.assertGreater(multiplier, 0)
                        for coefficient, q, floor in zip(a, result, ell):
                            self.assertLessEqual(coefficient / q, multiplier)
                            if q > floor:
                                self.assertEqual(coefficient / q, multiplier)

    def test_invalid_row_constraints(self):
        old = (F(1, 2), F(1, 2))
        for a, ell in (((F(-1), F(2)), (F(1, 4), F(1, 4))),
                       ((F(1), F(2)), (F(1, 2), F(1, 2))),
                       ((F(1), F(2)), (F(3, 4), F(1, 8))),
                       ((F(1), F(2)), (F(0), F(1, 4)))):
            with self.assertRaises(Refusal):
                solve_row(a, ell, old, Budget())

    def test_update_is_dense_common_leaf_proxy_optimum(self):
        for symmetric in (False, True):
            for kappa in (F(0), F(2, 3)):
                for c in (F(1, 2), F(4, 5)):
                    with self.subTest(tree=symmetric, kappa=kappa, c=c):
                        budget = Budget()
                        model = small_model(budget, symmetric)
                        data = Dataset.build(model, (((F(1, 4), F(3, 4)), 0, F(1)),
                                                     ((F(3, 5), F(2, 5)), 1, F(9))), budget)
                        summary = count_shard(model, data, (0, 1), budget)
                        reference = dense(model, data)
                        tree = model.tree
                        children = {n: row for n, row in enumerate(tree.children) if row}
                        expected = []
                        for j, block in enumerate(model.rows):
                            parent = {n: block[s] for s, n in enumerate(tree.internal)}
                            coefficients = dense_node_coefficients(0, children, parent,
                                                                    reference["counts"][j], kappa)
                            expected.append(tuple(enumerate_waterfill(coefficients[n],
                                tuple(max(tree.deltas[n], c * q) for q in parent[n]), parent[n])
                                for n in tree.internal))
                        candidate, receipt = step(model, summary, c, kappa, budget)
                        self.assertEqual(candidate.rows, tuple(expected))
                        self.assertEqual(inner_gap(model, summary, candidate, c, kappa, budget), F(0))
                        self.assertEqual(receipt["parent"], model.identity)
                        for j in range(len(model.rows)):
                            self.assertEqual(sum(candidate.leaf_probability(j, token, budget)
                                                 for token in range(len(tree.leaves))), F(1))
                            for token in range(len(tree.leaves)):
                                self.assertGreaterEqual(candidate.leaf_probability(j, token, budget),
                                    c ** len(tree.token_path(token)) * model.leaf_probability(j, token, budget))

    def test_unseen_subtree_rows_stay_but_absolute_mass_changes(self):
        budget = Budget()
        model = small_model(budget, symmetric=True)
        data = Dataset.build(model, (((F(1, 2), F(1, 2)), 0, F(1)),), budget)
        summary = count_shard(model, data, (0,), budget)
        candidate, _ = step(model, summary, F(1, 2), F(0), budget)
        for j in range(2):
            self.assertEqual(candidate.rows[j][2], model.rows[j][2])
        self.assertNotEqual(candidate.node_mass(1, 2, budget), model.node_mass(1, 2, budget))
        self.assertNotEqual(candidate.leaf_probability(1, 3, budget), model.leaf_probability(1, 3, budget))
        self.assertGreater(inner_gap(model, summary, model, F(1, 2), F(0), budget), F(0))
        rows = [list(block) for block in candidate.rows]
        rows[0][2] = (F(1, 2), F(1, 2))
        changed = Model.build(model.tree, rows, budget)
        with self.assertRaises(Refusal):
            inner_gap(model, summary, changed, F(1, 2), F(0), budget)

    def test_zero_component_and_zero_weight_preserved(self):
        for weight in (F(0), F(1)):
            budget = Budget()
            model = small_model(budget)
            data = Dataset.build(model, (((F(1), F(0)), 0, weight),), budget)
            summary = count_shard(model, data, (0,), budget)
            candidate, receipt = step(model, summary, F(1, 2), F(1), budget)
            self.assertEqual(candidate.rows[1], model.rows[1])
            self.assertEqual(inner_gap(model, summary, candidate, F(1, 2), F(1), budget), F(0))
            if not weight:
                self.assertEqual(candidate, model)
                self.assertEqual(receipt["row_solves"], 0)

    def test_theorem_decrease_constant(self):
        budget = Budget()
        model = small_model(budget)
        result = decrease_bound(model, F(1, 2), F(0), F(1, 10), budget)
        self.assertEqual(result, {"d": F(1, 4000000), "s_min": F(1, 100),
                                  "t_max": F(1, 11), "curvature": F(20000)})


if __name__ == "__main__":
    unittest.main()

