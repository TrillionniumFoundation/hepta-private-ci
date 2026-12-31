"""Seven exact controls for partial publication; no model or owner execution."""

import itertools
import unittest
from fractions import Fraction as F

from partial_publication import analyze_publication_order

EDIT_QUADRUPLES = (
    ((1, 0), (0, 1), (2, -1), (-1, -2)),
    ((-2, 0), (1, 1), (0, -3), (2, 2)),
    ((3, -1), (2, 0), (-2, 1), (1, -3)),
)
ROWS = (((1, -1), F(2), F(1, 3)),
        ((2, 1), F(-2), F(2, 3)),
        ((0, 1), F(1), F(5, 4)))
ANCHOR = (F(-1, 2), F(1, 4))
REGULARIZATION = F(1, 3)
NORMALIZATION = F(9, 4)


def direct_weighted_loss(words, scale):
    """Raw row residuals and aligned prior, independent of selector formulas."""
    point = tuple(F(value, scale) for value in words)
    value = F(0)
    for features, target, weight in ROWS:
        prediction = sum((entry * coordinate for entry, coordinate in zip(features, point)), F(0))
        value += weight * (prediction - target) ** 2 / (2 * NORMALIZATION)
    value += REGULARIZATION * sum(
        ((coordinate - anchor) ** 2 for coordinate, anchor in zip(point, ANCHOR)), F(0)
    ) / 2
    return value


def weighted_objective_coefficients():
    matrix = tuple(
        tuple(
            sum((weight * features[i] * features[j] for features, _, weight in ROWS), F(0)) / NORMALIZATION
            + (REGULARIZATION if i == j else 0)
            for j in range(2)
        )
        for i in range(2)
    )
    linear = tuple(
        sum((weight * target * features[i] for features, target, weight in ROWS), F(0)) / NORMALIZATION
        + REGULARIZATION * ANCHOR[i]
        for i in range(2)
    )
    return matrix, linear


def words_at(baseline, edits, mask):
    return tuple(
        baseline[column] + sum(edits[i][column] for i in range(len(edits)) if mask & (1 << i))
        for column in range(len(baseline))
    )


def analyze_scalar(edits, costs=None, common=0, baseline=0, scale=1, low=-100, high=100):
    if costs is None:
        costs = (0,) * len(edits)
    return analyze_publication_order(
        ((1,),), (1,), (baseline,), tuple((edit,) for edit in edits), costs,
        common_cost_upper_bound=common, scale=scale,
        minimum_word=low, maximum_word=high,
    )


class PartialPublicationControls(unittest.TestCase):
    def test_01_raw_weighted_loss_subsets_marginals_orders_and_prefixes(self):
        matrix, linear = weighted_objective_coefficients()
        costs = (F(1, 32), F(1, 16), F(3, 32), F(1, 8))
        common = F(1, 7)
        configurations = subsets = marginals = orders = prefixes = 0
        for baseline in itertools.product((-4, 0, 4), repeat=2):
            for edits in EDIT_QUADRUPLES:
                with self.subTest(baseline=baseline, edits=edits):
                    result = analyze_publication_order(
                        matrix, linear, baseline, edits, costs,
                        common_cost_upper_bound=common, scale=4,
                    )
                    self.assertEqual(result.checked_subsets, 16)
                    self.assertTrue(result.every_prefix_in_word_range)
                    baseline_loss = direct_weighted_loss(baseline, 4)
                    direct = {}
                    for mask in range(16):
                        selected = tuple(i for i in range(4) if mask & (1 << i))
                        raw_gain = baseline_loss - direct_weighted_loss(words_at(baseline, edits, mask), 4)
                        direct[mask] = raw_gain - sum((costs[i] for i in selected), F(0)) - common
                        expansion = sum((result.net_single_gains[i] for i in selected), F(0))
                        expansion -= sum(
                            (result.interaction_matrix[i][j] for i in selected for j in selected if i < j), F(0)
                        )
                        self.assertEqual(direct[mask], expansion - common)
                        subsets += 1
                    self.assertEqual(direct[0], -common)
                    self.assertEqual(direct[15], result.full_batch_total_lower_bound)
                    self.assertEqual(result.full_batch_words, words_at(baseline, edits, 15))
                    self.assertEqual(
                        result.full_batch_quadratic_gain,
                        baseline_loss - direct_weighted_loss(result.full_batch_words, 4),
                    )
                    for i in range(4):
                        actual_marginals = []
                        for mask in range(16):
                            if mask & (1 << i):
                                continue
                            marginal = direct[mask | (1 << i)] - direct[mask]
                            expansion = result.net_single_gains[i] - sum(
                                (result.interaction_matrix[i][j] for j in range(4) if mask & (1 << j)), F(0)
                            )
                            self.assertEqual(marginal, expansion)
                            actual_marginals.append(marginal)
                            marginals += 1
                        witness = result.worst_predecessor_masks[i]
                        self.assertFalse(witness & (1 << i))
                        self.assertEqual(min(actual_marginals), result.worst_marginals[i])
                        self.assertEqual(direct[witness | (1 << i)] - direct[witness], min(actual_marginals))
                    every_non_decreasing = True
                    every_strict = True
                    for order in itertools.permutations(range(4)):
                        mask = 0
                        prior = direct[mask]
                        for i in order:
                            mask |= 1 << i
                            current = baseline_loss - direct_weighted_loss(words_at(baseline, edits, mask), 4)
                            current -= sum((costs[j] for j in range(4) if mask & (1 << j)), F(0)) + common
                            self.assertEqual(current, direct[mask])
                            every_non_decreasing &= current >= prior
                            every_strict &= current > prior
                            prior = current
                            prefixes += 1
                        orders += 1
                    self.assertEqual(result.algebraic_every_order_non_decreasing, every_non_decreasing)
                    self.assertEqual(result.algebraic_every_order_strictly_increasing, every_strict)
                    self.assertEqual(
                        result.quadratic_order_gate,
                        every_non_decreasing and result.every_prefix_in_word_range
                        and result.full_batch_total_lower_bound > 0,
                    )
                configurations += 1
        self.assertEqual((configurations, subsets, marginals, orders, prefixes), (27, 432, 864, 648, 2592))
        print(
            f"CONFIGURATIONS={configurations}; SUBSETS={subsets}; MARGINALS={marginals}; "
            f"ORDERS={orders}; NONEMPTY_PREFIXES={prefixes}; RAW_WEIGHTED_OBJECTIVE_COUNT=1",
            flush=True,
        )


    def test_02_every_nonempty_subset_positive_does_not_ensure_monotonic_order(self):
        result = analyze_scalar((1, 2), scale=2)
        direct = {}
        for mask in (1, 2, 3):
            point = F(sum((1, 2)[i] for i in range(2) if mask & (1 << i)), 2)
            direct[mask] = F(1, 2) - (point - 1) ** 2 / 2
        self.assertEqual(direct, {1: F(3, 8), 2: F(1, 2), 3: F(3, 8)})
        self.assertTrue(all(gain > 0 for gain in direct.values()))
        self.assertEqual(result.full_batch_total_lower_bound, F(3, 8))
        self.assertEqual(result.worst_marginals, (F(-1, 8), F(0)))
        self.assertEqual(result.worst_predecessor_masks, (2, 1))
        self.assertEqual(direct[3] - direct[2], F(-1, 8))
        self.assertFalse(result.algebraic_every_order_non_decreasing)
        self.assertFalse(result.algebraic_every_order_strictly_increasing)
        self.assertFalse(result.quadratic_order_gate)
        print("ALL_NONEMPTY_SUBSETS_POSITIVE; FULL_GAIN=3/8; ORDER_SECOND_MARGIN=-1/8; ORDER_GATE_REJECTED", flush=True)

    def test_03_orthogonal_edits_pass_strict_order_and_full_cost_gate(self):
        result = analyze_publication_order(
            ((2, 0), (0, 3)), (2, 3), (0, 0), ((1, 0), (0, 1)), (F(1, 4), F(1, 2)),
            common_cost_upper_bound=F(1, 8), scale=1, minimum_word=0, maximum_word=1,
        )
        self.assertEqual(result.net_single_gains, (F(3, 4), F(1)))
        self.assertEqual(result.worst_marginals, (F(3, 4), F(1)))
        self.assertEqual(result.worst_predecessor_masks, (0, 0))
        self.assertEqual(result.full_batch_quadratic_gain, F(5, 2))
        self.assertEqual(result.full_batch_incremental_lower_bound, F(7, 4))
        self.assertEqual(result.full_batch_total_lower_bound, F(13, 8))
        self.assertEqual(result.full_batch_words, (1, 1))
        self.assertEqual(result.common_cost_upper_bound, F(1, 8))
        self.assertTrue(result.algebraic_every_order_non_decreasing)
        self.assertTrue(result.algebraic_every_order_strictly_increasing)
        self.assertTrue(result.every_prefix_in_word_range)
        self.assertTrue(result.quadratic_order_gate)
        print("STRICT_ORDER_MARGINS=(3/4,1); COMMON_COST=1/8; FULL_TOTAL=13/8; ORDER_GATE_ACCEPTED", flush=True)

    def test_04_cooperative_bundle_can_require_negative_first_step(self):
        result = analyze_scalar((3, -2))
        self.assertEqual(result.net_single_gains, (F(-3, 2), F(-4)))
        self.assertEqual(result.interaction_matrix[0][1], F(-6))
        self.assertEqual(result.full_batch_quadratic_gain, F(1, 2))
        self.assertEqual(result.full_batch_words, (1,))
        self.assertFalse(result.algebraic_every_order_non_decreasing)
        self.assertFalse(result.quadratic_order_gate)
        self.assertEqual(result.worst_predecessor_masks, (0, 0))
        print("COOPERATIVE_SINGLES=(-3/2,-4); CROSS=-6; FULL_GAIN=1/2; EVERY_ORDER_HAS_NEGATIVE_FIRST_STEP", flush=True)

    def test_05_word_envelope_detects_hidden_prefix_and_clipping_changes_result(self):
        result = analyze_scalar((2, -2), baseline=2, low=-3, high=3)
        self.assertEqual(result.full_batch_words, (2,))
        self.assertTrue(-3 <= result.full_batch_words[0] <= 3)
        self.assertEqual(result.coordinate_minimum_words, (0,))
        self.assertEqual(result.coordinate_maximum_words, (4,))
        self.assertFalse(result.every_prefix_in_word_range)
        self.assertFalse(result.quadratic_order_gate)
        values = [2 + sum(edit for i, edit in enumerate((2, -2)) if mask & (1 << i)) for mask in range(4)]
        self.assertEqual((min(values), max(values)), (0, 4))
        clipped_forward = 2
        for edit in (2, -2):
            clipped_forward = min(3, max(-3, clipped_forward + edit))
        clipped_reverse = 2
        for edit in (-2, 2):
            clipped_reverse = min(3, max(-3, clipped_reverse + edit))
        self.assertEqual((clipped_forward, clipped_reverse), (1, 2))
        self.assertNotEqual(clipped_forward, result.full_batch_words[0])
        print("WORD_ENVELOPE=(0,4); FULL_WORD=2_VALID; PREFIX=4_INVALID; CLIPPED_FORWARD=1; REVERSE=2", flush=True)


    def test_06_shared_cost_and_nonadditive_actual_cost_are_separate(self):
        arguments = {
            "matrix": ((2, 0), (0, 3)), "linear": (2, 3), "baseline_words": (0, 0),
            "edit_words": ((1, 0), (0, 1)), "per_edit_cost_upper_bounds": (F(1, 4), F(1, 2)),
            "scale": 1,
        }
        common_one = analyze_publication_order(**arguments, common_cost_upper_bound=1)
        self.assertTrue(common_one.algebraic_every_order_non_decreasing)
        self.assertTrue(common_one.quadratic_order_gate)
        self.assertEqual(F(1) - F(1, 4) - 1, F(-1, 4))
        self.assertEqual(common_one.full_batch_total_lower_bound, F(3, 4))
        common_two = analyze_publication_order(**arguments, common_cost_upper_bound=2)
        self.assertTrue(common_two.algebraic_every_order_non_decreasing)
        self.assertEqual(common_two.full_batch_total_lower_bound, F(-1, 4))
        self.assertFalse(common_two.quadratic_order_gate)
        self.assertEqual(common_two.common_cost_upper_bound, 2)

        empty = analyze_scalar((), common=F(3, 7))
        self.assertEqual(empty.checked_subsets, 1)
        self.assertEqual(empty.full_batch_total_lower_bound, F(-3, 7))
        self.assertTrue(empty.algebraic_every_order_non_decreasing)
        self.assertFalse(empty.algebraic_every_order_strictly_increasing)
        self.assertFalse(empty.quadratic_order_gate)
        tie = analyze_scalar((2,))
        self.assertEqual(tie.worst_marginals, (F(0),))
        self.assertTrue(tie.algebraic_every_order_non_decreasing)
        self.assertFalse(tie.algebraic_every_order_strictly_increasing)
        self.assertFalse(tie.quadratic_order_gate)

        surrogate = analyze_publication_order(
            ((2, 0), (0, 2)), (2, 2), (0, 0), ((1, 0), (0, 1)), (F(3, 4), F(3, 4)),
            common_cost_upper_bound=0, scale=1,
        )
        true_cost = (F(0), F(0), F(0), F(3, 2))
        actual_values = []
        surrogate_values = []
        for mask in range(4):
            point = tuple(F(int(bool(mask & (1 << i)))) for i in range(2))
            actual_gross = -sum((coordinate * coordinate - 2 * coordinate for coordinate in point), F(0))
            cost_bound = F(3, 4) * sum(bool(mask & (1 << i)) for i in range(2))
            self.assertLessEqual(true_cost[mask], cost_bound)
            actual_values.append(actual_gross - true_cost[mask])
            surrogate_values.append(actual_gross - cost_bound)
        self.assertEqual(actual_values, [F(0), F(1), F(1), F(1, 2)])
        self.assertEqual(surrogate_values, [F(0), F(1, 4), F(1, 4), F(1, 2)])
        self.assertTrue(surrogate.algebraic_every_order_strictly_increasing)
        self.assertTrue(surrogate.quadratic_order_gate)
        self.assertEqual(actual_values[3] - actual_values[1], F(-1, 2))
        print(
            "COMMON_COST_CHARGED_EMPTY; MONOTONIC_PREFIX_MAY_BE_NEGATIVE; "
            "FULL_MAY_FAIL_COMMON_COST; ADDITIVE_SURROGATE_STRICT_BUT_TRUE_SECOND_MARGIN=-1/2",
            flush=True,
        )

    def test_07_invalid_cost_words_duplicate_and_psd_contracts_refused(self):
        def call(**overrides):
            arguments = {
                "matrix": ((1,),), "linear": (1,), "baseline_words": (0,),
                "edit_words": ((1,),), "per_edit_cost_upper_bounds": (0,),
                "common_cost_upper_bound": 0, "scale": 1,
                "minimum_word": -10, "maximum_word": 10,
            }
            arguments.update(overrides)
            return analyze_publication_order(**arguments)

        invalid = (
            ("negative edit cost", lambda: call(per_edit_cost_upper_bounds=(-1,))),
            ("wrong cost count", lambda: call(per_edit_cost_upper_bounds=())),
            ("float edit cost", lambda: call(per_edit_cost_upper_bounds=(0.0,))),
            ("bool edit cost", lambda: call(per_edit_cost_upper_bounds=(False,))),
            ("negative common cost", lambda: call(common_cost_upper_bound=-1)),
            ("float common cost", lambda: call(common_cost_upper_bound=0.0)),
            ("bool common cost", lambda: call(common_cost_upper_bound=True)),
            ("float matrix", lambda: call(matrix=((1.0,),))),
            ("bool matrix", lambda: call(matrix=((True,),))),
            ("float linear", lambda: call(linear=(1.0,))),
            ("negative Hessian", lambda: call(matrix=((-1,),))),
            ("zero pivot nonzero column", lambda: call(matrix=((0, 1), (1, 0)), linear=(1, 1), baseline_words=(0, 0), edit_words=((1, 0),))),
            ("nonsymmetric", lambda: call(matrix=((1, 1), (0, 1)), linear=(1, 1), baseline_words=(0, 0), edit_words=((1, 0),))),
            ("wrong matrix dimensions", lambda: call(matrix=((1, 0),))),
            ("wrong linear dimensions", lambda: call(linear=(1, 1))),
            ("empty dimension", lambda: call(matrix=(), linear=(), baseline_words=(), edit_words=(), per_edit_cost_upper_bounds=())),
            ("too many edits", lambda: call(edit_words=tuple((i,) for i in range(1, 10)), per_edit_cost_upper_bounds=(0,) * 9)),
            ("duplicate payload", lambda: call(edit_words=((1,), (1,)), per_edit_cost_upper_bounds=(0, 0))),
            ("zero payload", lambda: call(edit_words=((0,),))),
            ("float word", lambda: call(baseline_words=(0.0,))),
            ("bool word", lambda: call(baseline_words=(False,))),
            ("float delta", lambda: call(edit_words=((1.0,),))),
            ("bool delta", lambda: call(edit_words=((True,),))),
            ("fraction delta", lambda: call(edit_words=((F(1),),))),
            ("delta shape", lambda: call(edit_words=((1, 0),))),
            ("delta magnitude", lambda: call(edit_words=((1 << 64,),))),
            ("baseline range", lambda: call(baseline_words=(11,))),
            ("zero scale", lambda: call(scale=0)),
            ("fraction scale", lambda: call(scale=F(1))),
            ("bool scale", lambda: call(scale=True)),
            ("invalid interval", lambda: call(minimum_word=1)),
            ("bool interval", lambda: call(minimum_word=False)),
            ("rational bit bound", lambda: call(linear=(F(1 << 256),))),
        )
        for name, operation in invalid:
            with self.subTest(contract=name), self.assertRaises(ValueError):
                operation()
        self.assertEqual(len(invalid), 33)
        print(f"INVALID_CONTRACTS={len(invalid)}; EXACT_WORD_PSD_AND_COST_VALIDATOR_REUSED", flush=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
