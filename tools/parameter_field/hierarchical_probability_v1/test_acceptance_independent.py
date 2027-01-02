"""Independent exact-rational acceptance review; no production core is changed.

The dense oracle expands global leaf proxy coefficients, then enumerates each
lower-simplex's linear vertices. It does not call production row_problems.
Every complete tested pipeline retains one cumulative Budget object.
"""
from dataclasses import replace
from fractions import Fraction as F
import unittest

from .acceptance import directed, inner_gap_upper, log_inverse_upper, assess
from .arithmetic import Budget, Refusal
from .model import Model, Tree
from .statistics import Dataset, count_shard, global_gap
from .interval_statistics import interval_count_shard, interval_global_gap, count_error_bound
from .solver import step, inner_gap, decrease_bound
from .saving import quantize, encode, decode

ZERO, ONE = F(0), F(1)


def flat_fixture(budget, weight=ONE):
    tree = Tree.build(((1, 2), (), ()), (F(1, 8), None, None), (None, 0, 1), budget)
    model = Model.build(tree, (((F(1, 2), F(1, 2)),),), budget)
    data = Dataset.build(model, (((ONE,), 0, weight),), budget)
    return model, data, count_shard(model, data, (0,), budget)


def branch_fixture(budget, unseen=False):
    tree = Tree.build(((1, 2), (3, 4), (5, 6), (), (), (), ()),
                      (F(1, 16), F(1, 16), F(1, 16), None, None, None, None),
                      (None, None, None, 0, 1, 2, 3), budget)
    model = Model.build(tree, (
        ((F(3, 4), F(1, 4)), (F(5, 8), F(3, 8)), (F(1, 2), F(1, 2))),
        ((F(1, 4), F(3, 4)), (F(3, 8), F(5, 8)), (F(3, 4), F(1, 4))),
    ), budget)
    rows = [((F(1, 3), F(2, 3)), 0, ONE),
            ((F(2, 5), F(3, 5)), 1, F(3, 2))]
    if not unseen:
        rows.append(((F(3, 4), F(1, 4)), 2, F(1, 2)))
    data = Dataset.build(model, rows, budget)
    return model, data, count_shard(model, data, tuple(range(len(rows))), budget)


def dense_proxy_gap(model, summary, candidate, c, kappa):
    """All-leaf exact proxy oracle, including unobserved subtrees."""
    tree = model.tree

    def descendants(node):
        if not tree.children[node]:
            return (node,)
        return tuple(leaf for child in tree.children[node] for leaf in descendants(child))

    def expand(component, node=0, mass=ONE):
        if not tree.children[node]:
            return {node: mass}
        result = {}
        for child, q in zip(tree.children[node], model.rows[component][tree.slots[node]]):
            result.update(expand(component, child, mass * q))
        return result

    count_rows, total = dict(summary.counts), ZERO
    for j in range(len(model.rows)):
        masses = expand(j)
        counts = {leaf: count_rows.get(token, (ZERO,) * len(model.rows))[j]
                  for token, leaf in enumerate(tree.leaves)}
        n = sum(counts.values(), ZERO)
        proxy = {leaf: counts[leaf] + kappa * n * masses[leaf] for leaf in masses}
        for node in tree.internal:
            a = tuple(sum((proxy[leaf] for leaf in descendants(child)), ZERO)
                      for child in tree.children[node])
            old = model.rows[j][tree.slots[node]]
            lower = tuple(max(tree.deltas[node], c * value) for value in old)
            q = candidate.rows[j][tree.slots[node]]
            if any(value < ell for value, ell in zip(q, lower)):
                raise ValueError("oracle retention")
            costs = tuple(-coefficient / value for coefficient, value in zip(a, q))
            vertex_costs = []
            for high in range(len(lower)):
                vertex = list(lower)
                vertex[high] += ONE - sum(lower, ZERO)
                vertex_costs.append(sum((z * value for z, value in zip(costs, vertex)), ZERO))
            gap = sum((z * value for z, value in zip(costs, q)), ZERO) - min(vertex_costs)
            assert gap >= ZERO
            total += gap
    return total


def reference_decrease(model, c, kappa, eps):
    delta = min(model.tree.deltas[node] for node in model.tree.internal)
    s, mu = delta ** model.tree.depth, delta ** (model.tree.depth - 1)
    t = (1 - c) * mu / (c + (1 - c) * mu)
    curvature = 2 * (1 + kappa) / (s * s)
    return min(t * eps, eps * eps / curvature) / 2, s


def reference_log(value):
    k = 0
    while value * (1 << k) < 1:
        k += 1
    return F(7 * k, 10)


class ArithmeticIndependentTests(unittest.TestCase):
    def test_directed_both_signs_grid_and_invalid_precision(self):
        budget = Budget()
        for precision in (1, 3, 17, 64, 128):
            scale = 1 << precision
            for value in (F(-71, 9), F(-7, 3), F(-1, 13), ZERO, F(1, 13), F(7, 3), F(21, 8)):
                lo, hi = directed(value, precision, False, budget), directed(value, precision, True, budget)
                self.assertLessEqual(lo, value)
                self.assertLessEqual(value, hi)
                self.assertLessEqual(hi - lo, F(1, scale))
                self.assertEqual((lo * scale).denominator, 1)
                self.assertEqual((hi * scale).denominator, 1)
                if (value * scale).denominator == 1:
                    self.assertEqual(lo, hi)
        for invalid in (0, 129, -1, True, F(2), 2.0):
            with self.subTest(precision=invalid), self.assertRaises(Refusal):
                directed(F(1, 3), invalid, True, budget)

    def test_log_bound_exact_rational_reference_and_domain(self):
        budget, z = Budget(), F(7, 10)
        self.assertEqual(ONE + z + z*z/2 + z*z*z/6, F(12013, 6000))
        self.assertGreater(F(12013, 6000), 2)
        for value in (ONE, F(3, 4), F(1, 2), F(3, 8), F(1, 8), F(1, 1 << 30),
                      F(1, 1 << 512), F(7, 1 << 35)):
            self.assertEqual(log_inverse_upper(value, budget), reference_log(value))
        for invalid in (ZERO, F(-1), F(2), True, 0.5):
            with self.subTest(value=invalid), self.assertRaises(Refusal):
                log_inverse_upper(invalid, budget)


class InnerGapIndependentTests(unittest.TestCase):
    def test_directed_upper_encloses_dense_exact_and_saved_proxy(self):
        budget = Budget()
        model, _, summary = branch_fixture(budget)
        for c in (F(1, 2), F(3, 4)):
            for kappa in (ZERO, F(2, 3), ONE):
                proposed, _ = step(model, summary, c, kappa, budget)
                saved = quantize(model, proposed, c, 12, budget)
                metadata, payload = encode(saved, 12, budget)
                readback = decode(metadata, payload, budget)
                self.assertEqual(readback, saved)
                for candidate in (model, proposed, readback):
                    oracle = dense_proxy_gap(model, summary, candidate, c, kappa)
                    self.assertEqual(inner_gap(model, summary, candidate, c, kappa, budget), oracle)
                    previous = None
                    for precision in (1, 4, 12, 48, 96, 128):
                        upper = inner_gap_upper(model, summary, candidate, c, kappa, precision, budget)
                        self.assertGreaterEqual(upper, oracle)
                        self.assertEqual((upper * (1 << precision)).denominator, 1)
                        if previous is not None:
                            self.assertLessEqual(upper, previous)
                        previous = upper

    def test_retention_unseen_subtree_and_stale_parent_rejected(self):
        budget = Budget()
        model, _, summary = branch_fixture(budget, unseen=True)
        rows = [list(block) for block in model.rows]
        rows[0][0] = (F(1, 4), F(3, 4))
        violates = Model.build(model.tree, rows, budget)
        with self.assertRaisesRegex(Refusal, "retention"):
            inner_gap_upper(model, summary, violates, F(3, 4), ONE, 64, budget)
        rows = [list(block) for block in model.rows]
        rows[0][2] = (F(5, 8), F(3, 8))
        unseen = Model.build(model.tree, rows, budget)
        with self.assertRaisesRegex(Refusal, "unseen"):
            inner_gap_upper(model, summary, unseen, F(3, 4), ONE, 64, budget)
        with self.assertRaisesRegex(Refusal, "stale"):
            inner_gap_upper(unseen, summary, unseen, F(3, 4), ONE, 64, budget)

    def test_zero_weight_still_rejects_illegal_inner_precision(self):
        budget = Budget()
        model, _, summary = flat_fixture(budget, ZERO)
        for precision in (0, 129, True):
            with self.subTest(precision=precision), self.assertRaises(Refusal):
                inner_gap_upper(model, summary, model, F(1, 2), ONE, precision, budget)

    def test_structural_candidate_mismatch_rejected(self):
        budget = Budget()
        model, _, summary = flat_fixture(budget)
        other, _, _ = branch_fixture(budget)
        with self.assertRaisesRegex(Refusal, "structure"):
            inner_gap_upper(model, summary, other, F(1, 2), ONE, 64, budget)


class AcceptanceIndependentTests(unittest.TestCase):
    def test_epsilon_stop_precedes_candidate_and_validates_profile(self):
        budget = Budget()
        model, _, summary = flat_fixture(budget)
        result = assess(model, summary, object(), ZERO, F(1, 8), F(100),
                        F(1, 2), ONE, F(1, 8), 64, budget)
        self.assertEqual(result["status"], "epsilon_optimal")
        self.assertFalse(result["candidate_adopted"])
        self.assertEqual(result["mean_gap_upper"], F(1, 8))
        invalid = [(ZERO, ONE, 64), (ONE, ONE, 64), (F(1, 2), F(-1), 64),
                   (F(1, 2), ONE, 0), (F(1, 2), ONE, 129), (F(1, 2), ONE, True)]
        for c, kappa, precision in invalid:
            with self.subTest(c=c, kappa=kappa, precision=precision), self.assertRaises(Refusal):
                assess(model, summary, object(), ZERO, ZERO, ZERO, c, kappa, ONE, precision, budget)

    def test_count_error_charged_once_and_allowance_boundary(self):
        for weight in (ONE, F(7, 2)):
            budget = Budget()
            model, _, summary = flat_fixture(budget, weight)
            c, kappa, eps = F(1, 2), ONE, F(1, 2)
            candidate, _ = step(model, summary, c, kappa, budget)
            self.assertEqual(dense_proxy_gap(model, summary, candidate, c, kappa), ZERO)
            self.assertEqual(inner_gap_upper(model, summary, candidate, c, kappa, 32, budget), ZERO)
            gap = global_gap(model, summary, budget)["raw_gap"]
            d, s = reference_decrease(model, c, kappa, eps / 2)
            self.assertEqual(decrease_bound(model, c, kappa, eps / 2, budget)["d"], d)
            allowance = weight * d / 2
            error = allowance / (reference_log(s) * (1 + kappa))
            result = assess(model, summary, candidate, gap, gap, error, c, kappa, eps, 32, budget)
            self.assertEqual(result["raw_count_error_charge_upper"], allowance)
            self.assertEqual(result["raw_error_allowance"], allowance)
            self.assertEqual(result["status"], "accepted_update")
            self.assertEqual(result["mean_loss_decrease_lower"], d / 2)
            self.assertTrue(result["candidate_adopted"])
            # A mistaken 2*tau would reject the preceding exact-boundary case.
            above = assess(model, summary, candidate, gap, gap, error * F(1025, 1024),
                           c, kappa, eps, 32, budget)
            self.assertEqual(above["status"], "inconclusive")
            self.assertFalse(above["candidate_adopted"])
            self.assertEqual(above["mean_loss_decrease_lower"], ZERO)

    def test_half_epsilon_threshold_and_high_inner_error(self):
        budget = Budget()
        model, _, summary = flat_fixture(budget)
        c, kappa, eps = F(1, 2), ONE, F(1, 2)
        candidate, _ = step(model, summary, c, kappa, budget)
        upper = global_gap(model, summary, budget)["raw_gap"]
        boundary = assess(model, summary, candidate, eps / 2, upper, ZERO, c, kappa, eps, 64, budget)
        self.assertEqual(boundary["status"], "accepted_update")
        below = assess(model, summary, candidate, eps / 2 - F(1, 1000), upper, ZERO,
                       c, kappa, eps, 64, budget)
        self.assertEqual(below["status"], "inconclusive")
        unchanged = assess(model, summary, model, upper, upper, ZERO, c, kappa, eps, 64, budget)
        self.assertEqual(unchanged["status"], "inconclusive")
        self.assertGreater(unchanged["raw_inner_gap_upper"], unchanged["raw_error_allowance"])

    def test_invalid_bounds_zero_weight_stale_mass_and_retention(self):
        budget = Budget()
        model, _, summary = flat_fixture(budget)
        invalid = [(-ONE, ONE, ZERO, ONE), (ONE, ZERO, ZERO, ONE), (ZERO, ONE, -ONE, ONE),
                   (ZERO, ONE, ZERO, ZERO), (ZERO, ONE, ZERO, -ONE),
                   (ZERO, ONE, ZERO, True), (ZERO, 1.0, ZERO, ONE)]
        for lower, upper, error, eps in invalid:
            with self.subTest(bounds=(lower, upper, error, eps)), self.assertRaises(Refusal):
                assess(model, summary, model, lower, upper, error, F(1, 2), ONE, eps, 64, budget)
        zero_model, _, zero_summary = flat_fixture(budget, ZERO)
        with self.assertRaisesRegex(Refusal, "positive weight"):
            assess(zero_model, zero_summary, zero_model, ZERO, ZERO, ZERO, F(1, 2), ONE, ONE, 64, budget)
        changed = Model.build(model.tree, (((F(3, 4), F(1, 4)),),), budget)
        with self.assertRaisesRegex(Refusal, "stale"):
            assess(changed, summary, object(), ZERO, ZERO, ZERO, F(1, 2), ONE, ONE, 64, budget)
        with self.assertRaisesRegex(Refusal, "mass"):
            assess(model, replace(summary, weight=F(2)), object(), ZERO, ZERO, ZERO,
                   F(1, 2), ONE, ONE, 64, budget)
        violates = Model.build(model.tree, (((F(1, 8), F(7, 8)),),), budget)
        with self.assertRaisesRegex(Refusal, "retention"):
            assess(model, summary, violates, F(3, 4), F(3, 4), ZERO, F(1, 2), ONE, F(1, 2), 64, budget)

    def test_interval_to_saved_candidate_keeps_one_budget(self):
        budget = Budget()
        model, data, exact_summary = branch_fixture(budget)
        points = [budget.operations]
        intervals = interval_count_shard(model, data, tuple(range(len(data.rows))), 96, budget)
        gap = interval_global_gap(model, intervals, budget, precision=96)
        error = count_error_bound(model, intervals, budget)
        actual, produced = dict(exact_summary.counts), dict(intervals.producer.counts)
        actual_error = sum((abs(a - b) for token in actual for a, b in zip(actual[token], produced[token])), ZERO)
        self.assertLessEqual(actual_error, error)
        self.assertLessEqual(error, len(model.rows) * exact_summary.weight / (1 << 96))
        exact_gap = global_gap(model, exact_summary, budget)["raw_gap"]
        self.assertLessEqual(gap["raw_lower"], exact_gap)
        self.assertLessEqual(exact_gap, gap["raw_upper"])
        points.append(budget.operations)
        c, kappa = F(1, 2), ONE
        proposed, _ = step(model, intervals.producer, c, kappa, budget)
        saved = quantize(model, proposed, c, 53, budget)
        metadata, payload = encode(saved, 53, budget)
        readback = decode(metadata, payload, budget)
        points.append(budget.operations)
        eps = exact_gap / (2 * exact_summary.weight)
        result = assess(model, intervals.producer, readback, gap["raw_lower"], gap["raw_upper"],
                        error, c, kappa, eps, 96, budget)
        oracle = dense_proxy_gap(model, intervals.producer, readback, c, kappa)
        self.assertGreaterEqual(result["raw_inner_gap_upper"], oracle)
        d, s = reference_decrease(model, c, kappa, eps / 2)
        tau = reference_log(s) * (1 + kappa) * error
        self.assertEqual(result["raw_count_error_charge_upper"], tau)
        self.assertEqual(result["raw_error_allowance"], exact_summary.weight * d / 2)
        accepted = (gap["raw_lower"] >= exact_summary.weight * eps / 2
                    and result["raw_inner_gap_upper"] + tau <= exact_summary.weight * d / 2)
        self.assertEqual(result["candidate_adopted"], accepted)
        points.append(budget.operations)
        self.assertTrue(all(right > left for left, right in zip(points, points[1:])))

    def test_repeated_assessments_exhaust_same_budget(self):
        budget = Budget(limit=1000)
        model, _, summary = flat_fixture(budget)
        candidate, _ = step(model, summary, F(1, 2), ONE, budget)
        previous, completed, exhausted = budget.operations, 0, False
        for _ in range(100):
            try:
                result = assess(model, summary, candidate, F(3, 4), F(3, 4), ZERO,
                                F(1, 2), ONE, F(1, 2), 64, budget)
            except Refusal as error:
                self.assertIn("operation budget", str(error))
                exhausted = True
                break
            self.assertEqual(result["status"], "accepted_update")
            self.assertGreater(budget.operations, previous)
            previous = budget.operations
            completed += 1
        self.assertTrue(exhausted)
        self.assertGreater(completed, 0)
        self.assertEqual(budget.operations, budget.limit + 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
