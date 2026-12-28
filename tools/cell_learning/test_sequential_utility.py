import dataclasses
from fractions import Fraction as F
import itertools
import math
import unittest

from sequential_utility import Contract, CostAxis, PairedUnit, Refusal, replay, risk_share


PARENT = "a" * 64
CANDIDATE = "b" * 64


def contract(**changes):
    value = Contract(
        trial_id="trial-1",
        parent_sha256=PARENT,
        candidate_sha256=CANDIDATE,
        population_id="frozen-task-domain-v1",
        cost_protocol_id="owned-cpu-ns-v1",
        unit_kind="source-component",
        alpha=F(1, 20),
        minimum_gain=F(0),
        maximum_units=512,
        costs=(CostAxis("owned-cpu", "ns", F(1000), F(1, 1000)),),
    )
    return dataclasses.replace(value, **changes)


def unit(index, quality=F(1), **changes):
    value = PairedUnit(
        ordinal=index,
        unit_id=f"unit-{index}",
        source_components=(f"source-{index:04}",),
        parent_sha256=PARENT,
        candidate_sha256=CANDIDATE,
        parent_quality=F(0),
        candidate_quality=quality,
        parent_costs=(F(0),),
        candidate_costs=(F(0),),
    )
    return dataclasses.replace(value, **changes)


class SequentialUtilityTests(unittest.TestCase):
    def test_empty_prefix_has_unit_initial_capital(self):
        result = replay(contract(), ())
        self.assertEqual(result.capitals, (F(1), F(1), F(1)))
        self.assertEqual(result.mixture, 1)
        self.assertIsNone(result.first_crossing)
        self.assertFalse(result.production_reward_authorized)

    def test_all_prefixes_match_independent_direct_product(self):
        plan = contract()
        rows = tuple(unit(i + 1, F((i * 7) % 11, 10)) for i in range(17))
        for length in range(len(rows) + 1):
            result = replay(plan, rows[:length])
            expected = tuple(
                math.prod(1 + stake * row.candidate_quality / 2 for row in rows[:length])
                for stake in plan.stakes
            )
            self.assertEqual(result.capitals, expected)
            self.assertEqual(result.mixture, sum(expected) / len(expected))

    def test_equal_pair_and_zero_incremental_cost_remain_null(self):
        rows = tuple(unit(i, F(1, 2), parent_quality=F(1, 2),
                          parent_costs=(F(500),), candidate_costs=(F(500),))
                     for i in range(1, 90))
        result = replay(contract(), rows)
        self.assertEqual(result.mixture, 1)
        self.assertEqual(result.observed_utility_sum, 0)
        self.assertFalse(result.null_rejected)

    def test_positive_quality_can_lose_after_measured_cost(self):
        rows = tuple(unit(i, F(1, 4), candidate_costs=(F(1000),))
                     for i in range(1, 65))
        result = replay(contract(), rows)
        self.assertEqual(result.observed_utility_sum, F(-48))
        self.assertLess(result.mixture, 1)
        self.assertFalse(result.null_rejected)

    def test_exact_boundary_and_zero_capital_never_reset(self):
        plan = contract(stakes=(F(1),), minimum_gain=F(0))
        rows = (unit(1, F(0), parent_quality=F(1), candidate_costs=(F(1000),)),
                unit(2, F(1), parent_costs=(F(1000),)))
        self.assertEqual(replay(plan, rows[:1]).capitals, (F(0),))
        self.assertEqual(replay(plan, rows).capitals, (F(0),))

    def test_threshold_equality_crosses_and_first_crossing_is_retained(self):
        plan = contract(alpha=F(1, 2), stakes=(F(1),))
        positive = unit(1, F(1), parent_costs=(F(1000),))
        negative = unit(2, F(0), parent_quality=F(1), candidate_costs=(F(1000),))
        self.assertEqual(replay(plan, (positive,)).mixture, 2)
        result = replay(plan, (positive, negative))
        self.assertEqual(result.mixture, 0)
        self.assertEqual(result.first_crossing, 1)

    def test_identical_retries_do_not_multiply_evidence(self):
        rows = tuple(unit(i) for i in range(1, 31))
        duplicated = tuple(row for row in rows for _ in range(3))
        original = replay(contract(), rows)
        result = replay(contract(), duplicated)
        self.assertEqual(result.capitals, original.capitals)
        self.assertEqual(result.first_crossing, original.first_crossing)
        self.assertEqual(result.unique_units, 30)
        self.assertEqual(result.duplicate_replays, 60)

    def test_changed_replay_refuses_the_complete_prefix(self):
        first = unit(1)
        with self.assertRaisesRegex(Refusal, "replay conflicts"):
            replay(contract(), (first, dataclasses.replace(first, candidate_quality=F(0))))

    def test_source_alias_refuses_even_with_distinct_unit_identity(self):
        rows = (unit(1), unit(2, source_components=("source-0001",)))
        with self.assertRaisesRegex(Refusal, "source component is reused"):
            replay(contract(), rows)

    def test_batches_keep_correlated_components_in_one_unit(self):
        plan = contract(unit_kind="disjoint-batch")
        first = unit(1, source_components=("source-a", "source-b"))
        self.assertEqual(replay(plan, (first,)).unique_units, 1)
        second = unit(2, source_components=("source-b", "source-c"))
        with self.assertRaises(Refusal):
            replay(plan, (first, second))
        with self.assertRaises(Refusal):
            replay(contract(), (first,))

    def test_frozen_checkpoint_pair_is_checked_on_every_unit(self):
        for field in ("parent_sha256", "candidate_sha256"):
            with self.subTest(field=field), self.assertRaises(Refusal):
                replay(contract(), (unit(1, **{field: "c" * 64}),))

    def test_ordinal_gap_reordering_or_renumbered_replay_refuses(self):
        for rows in ((unit(2),), (unit(1), unit(3)), (unit(2), unit(1)),
                     (unit(1), dataclasses.replace(unit(1), ordinal=2))):
            with self.subTest(rows=rows), self.assertRaises(Refusal):
                replay(contract(), rows)

    def test_malformed_tail_cannot_return_earlier_success(self):
        rows = tuple(unit(i, parent_costs=(F(1000),)) for i in range(1, 40))
        self.assertTrue(replay(contract(), rows).null_rejected)
        with self.assertRaises(Refusal):
            replay(contract(), rows + (unit(40, candidate_quality=F(2)),))

    def test_all_cost_axes_are_required_and_bounded(self):
        axes = (CostAxis("cpu", "ns", F(10), F(1, 10)),
                CostAxis("wall", "ns", F(20), F(1, 20)))
        plan = contract(costs=axes)
        row = unit(1, parent_costs=(F(10), F(20)), candidate_costs=(F(0), F(0)))
        result = replay(plan, (row,))
        self.assertEqual(result.observed_utility_sum, 3)
        self.assertEqual(result.score_bound, 3)
        for costs in ((), (F(0),), (F(0), F(0), F(0)), (F(11), F(0)), (F(0), F(-1))):
            with self.subTest(costs=costs), self.assertRaises(Refusal):
                replay(plan, (dataclasses.replace(row, candidate_costs=costs),))

    def test_quality_bounds_and_exact_rational_type(self):
        for value in (True, False, 0.5, "1/2", F(-1), F(2), F(1, 2**129)):
            with self.subTest(value=value), self.assertRaises(Refusal):
                replay(contract(), (unit(1, candidate_quality=value),))
        class RationalSubclass(F):
            pass
        with self.assertRaises(Refusal):
            replay(contract(), (unit(1, RationalSubclass(1, 2)),))

    def test_contract_numeric_and_collection_refusals(self):
        changes = (
            {"alpha": 0}, {"alpha": 1}, {"alpha": True}, {"alpha": 0.05},
            {"minimum_gain": -1}, {"maximum_units": 0}, {"maximum_units": True},
            {"maximum_units": 4097}, {"stakes": [F(1, 2)]}, {"stakes": ()},
            {"stakes": (F(0),)}, {"stakes": (F(2),)}, {"stakes": (F(1), F(1))},
            {"costs": ()}, {"costs": [CostAxis("x", "ns", F(1), F(1))]},
            {"costs": (CostAxis("x", "ns", F(0), F(1)),)},
            {"costs": (CostAxis("x", "ns", F(1), F(-1)),)},
            {"unit_kind": "unknown"}, {"trial_id": "../bad id"},
        )
        for change in changes:
            with self.subTest(change=change), self.assertRaises(Refusal):
                replay(contract(**change), ())

    def test_duplicate_axis_and_invalid_digest_refuse(self):
        axis = CostAxis("cpu", "ns", F(10), F(1))
        with self.assertRaises(Refusal):
            replay(contract(costs=(axis, axis)), ())
        for digest in ("a" * 63, "A" * 64, "g" * 64, True):
            with self.subTest(digest=digest), self.assertRaises(Refusal):
                replay(contract(parent_sha256=digest), ())

    def test_bounded_eager_input_and_canonical_sources(self):
        for rows in ([unit(1)], iter((unit(1),)), (unit(1),) * 8193):
            with self.assertRaises(Refusal):
                replay(contract(), rows)
        for components in ((), ["a"], ("b", "a"), ("a", "a"), ("a b",)):
            with self.subTest(components=components), self.assertRaises(Refusal):
                replay(contract(unit_kind="disjoint-batch"),
                       (unit(1, source_components=components),))

    def test_reserving_more_than_fixed_horizon_refuses(self):
        with self.assertRaises(Refusal):
            replay(contract(maximum_units=1), (unit(1), unit(2)))

    def test_all_symmetric_sign_paths_have_exact_unit_terminal_expectation(self):
        plan = contract(stakes=(F(1, 4), F(1, 2), F(1)))
        total = F(0)
        for signs in itertools.product((-1, 1), repeat=8):
            rows = tuple(
                unit(i + 1, candidate_quality=F(sign > 0),
                     parent_quality=F(sign < 0),
                     parent_costs=(F(1000 if sign > 0 else 0),),
                     candidate_costs=(F(1000 if sign < 0 else 0),))
                for i, sign in enumerate(signs)
            )
            total += replay(plan, rows).mixture
        self.assertEqual(total / 2**8, 1)

    def test_risk_allocation_is_exact_and_summable(self):
        alpha = F(1, 20)
        for count in (1, 2, 7, 100):
            self.assertEqual(sum((risk_share(alpha, j) for j in range(1, count + 1)), F(0)),
                             alpha * F(count, count + 1))
        for number in (0, -1, True, 2**31):
            with self.assertRaises(Refusal):
                risk_share(alpha, number)


if __name__ == "__main__":
    unittest.main()
