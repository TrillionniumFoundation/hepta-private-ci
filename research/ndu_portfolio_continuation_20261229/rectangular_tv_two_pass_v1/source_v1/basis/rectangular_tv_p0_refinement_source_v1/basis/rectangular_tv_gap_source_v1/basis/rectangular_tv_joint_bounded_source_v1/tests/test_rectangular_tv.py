"""Ordinary fixed-graph tests; no runner or independent scientific oracle."""
import unittest
from dataclasses import replace
from fractions import Fraction as F
from time import monotonic_ns
from categorical256_ndu_interval_v1 import interval_fixed as f
from joint_bounded_score_v1 import leaf
from joint_bounded_score_v1.inherited_work import Work, BudgetStop
from joint_bounded_dag_v1 import Scope as DagScope
from tv104_p256_adapter_v1 import LawScope, CommonDenominatorLaw
from tv104_joint_bounded_dag_v1 import VERSION, Scope, RowBinding, Problem, ScoreLeaf, Chance, TVChance
from rectangular_tv_joint_bounded_v1 import bound, Progress


class RectangularTests(unittest.TestCase):
    def setUp(self):
        self.dag = DagScope("JOINT_BOUNDED_DAG_V1", leaf.VERSION, "task", "law",
            "objective", "fees", "point", "reports", 0, ("a", "b"), ("m",), (("x", "y"),))
        self.scope = Scope(VERSION, self.dag, "joint-model", "joint-axis", (RowBinding(2, "row2"),))

    def score(self, name, outcome, weights, eta):
        scope = leaf.Scope(leaf.VERSION, "task", "law", "objective", "fees", "point",
            name, "reports", 0, ("a", "b"), ("m",), ("context",), (("x", "y"),))
        return ScoreLeaf(leaf.Input(scope, (((F(1), F(0)), (F(0), F(1))),),
                                    (outcome,), weights, F(0), eta, 3))

    def problem(self, counts=(1, 1), radius=(2, 8), weights=(F(1, 4), F(3, 4))):
        n, b = sum(counts), radius[1]
        scope = LawScope("row2", "joint-model", "objective", "joint-axis", 0, (0, 1))
        law = CommonDenominatorLaw(scope, counts, n, *radius, n * b, tuple(c * b for c in counts))
        return Problem(self.scope, weights, F(0), (F(1),), 3,
            (self.score("s0", 0, weights, (F(1),)), self.score("s1", 1, weights, (F(1),)),
             TVChance((0, 1), law)), (F(0), F(0), F(0)))

    def work(self):
        return Work(100_000_000, monotonic_ns() + 300_000_000_000)

    def run_one(self, value):
        progress, work = Progress(), self.work()
        result = bound(value, expected_scope=value.binding, work=work, progress=progress)
        self.assertTrue(progress.returned)
        self.assertIs(result.fixed_p0, progress.fixed_result)
        self.assertEqual(result.fixed_gradient, result.fixed_p0.gradient)
        self.assertEqual(result.inner_gap, F(result.fixed_upper_units - result.lower_units, f.SCALE))
        self.assertGreaterEqual(result.inner_gap, 0)
        self.assertIsNone(result.robust_gradient)
        self.assertIsNone(result.global_policy_gap)
        self.assertIsNone(result.calibration_coverage)
        self.assertLessEqual(work.units, dict(result.planned)["reserved_units_upper_bound"])
        return result, progress, work

    def test_unreduced_radius_and_one_complete_P0(self):
        result, p, work = self.run_one(self.problem())
        row = p.extrema_rows[2]
        self.assertEqual((row["kernel_result"]["denominator"], row["scale"]), (8, 2))
        self.assertEqual(row["kernel_result"]["worst_numerators"], (6, 2))
        self.assertEqual(row["prepared_law"].numerators, (12, 4))
        self.assertEqual(row["prepared_law"].radius_denominator, 8)
        self.assertLess(result.lower_units, result.fixed_p0.value.lo)
        self.assertEqual((p.completed["fixed_p0_attempts"], p.completed["fixed_p0_returns"]), (1, 1))
        self.assertEqual(p.fixed_progress.completed["leaf_calls"], 2)

    def test_zero_radius_preserves_unreduced_words_and_ties(self):
        result, p, work = self.run_one(self.problem(radius=(0, 3), weights=(F(1, 2),) * 2))
        row = p.extrema_rows[2]
        self.assertEqual(row["kernel_result"]["sorted_positions"], (0, 1))
        self.assertEqual((row["scale"], row["prepared_law"].numerators), (3, (3, 3)))
        self.assertEqual(row["prepared_law"].radius_numerator, 0)

    def test_nominal_zero_mass_is_retained(self):
        result, p, work = self.run_one(self.problem(counts=(0, 2), radius=(1, 2)))
        self.assertEqual(p.extrema_rows[2]["prepared_law"].numerators, (2, 2))
        self.assertEqual(len(p.node_records[2]["probabilities"]), 2)
        self.assertLess(result.lower_units, result.fixed_p0.value.lo)

    def test_singleton_full_radius_allzero_score(self):
        weights, eta = (F(1, 4), F(3, 4)), (F(0),)
        scope = replace(self.scope, rows=(RowBinding(1, "row1"),))
        law_scope = LawScope("row1", "joint-model", "objective", "joint-axis", 0, (0,))
        law = CommonDenominatorLaw(law_scope, (3,), 3, 1, 1, 3, (3,))
        value = Problem(scope, weights, F(0), eta, 3,
            (self.score("s0", 0, weights, eta), TVChance((0,), law)), (F(0), F(0)))
        result, p, work = self.run_one(value)
        self.assertEqual((result.lower_units, result.fixed_upper_units, result.inner_gap), (0, 0, F(0)))
        self.assertEqual(p.extrema_rows[1]["kernel_result"]["sorted_positions"], (0,))

    def test_full_radius_stable_equal_values(self):
        result, p, work = self.run_one(self.problem(radius=(1, 1), weights=(F(1, 2),) * 2))
        raw = p.extrema_rows[2]["kernel_result"]
        self.assertEqual((raw["sorted_positions"], raw["worst_numerators"], raw["best_numerators"]),
                         ((0, 1), (2, 0), (0, 2)))

    def test_shared_child_and_unequal_depth(self):
        value = self.problem()
        value = replace(value, nodes=value.nodes + (Chance((2, 0), (F(1, 2), F(1, 2))),),
                        fees=value.fees + (F(0),))
        result, p, work = self.run_one(value)
        self.assertEqual((len(result.lower_nodes), p.completed["lower_backups"]), (4, 2))
        self.assertEqual((p.completed["extrema_returns"], p.fixed_progress.completed["leaf_calls"]), (1, 2))
        self.assertEqual(result.uncertainty_spec[-1].kind, "FIXED")

    def test_original_scope_rejects_before_lower(self):
        value, p = self.problem(), Progress()
        expected = replace(self.scope, dag_scope=replace(self.dag, objective_id="other"))
        with self.assertRaisesRegex(ValueError, "WIDE_SCOPE_MISMATCH"):
            bound(value, expected_scope=expected, work=self.work(), progress=p)
        self.assertIsNone(p.fixed_result)
        self.assertEqual((p.lower_units, p.extrema_rows, p.fixed_progress.leaves), ({}, {}, {}))

    def test_shared_budget_stops_after_fixed_model(self):
        class StopAtExtrema(Work):
            def take(self, kind, units=1):
                if kind == "tv_extrema_reserved":
                    self.limit = self.units
                return super().take(kind, units)
        p = Progress()
        work = StopAtExtrema(100_000_000, monotonic_ns() + 300_000_000_000)
        with self.assertRaises(BudgetStop):
            bound(self.problem(), expected_scope=self.scope, work=work, progress=p)
        self.assertIsNotNone(p.fixed_result)
        self.assertFalse(p.returned)
        self.assertEqual(p.completed["extrema_attempts"], 0)
        self.assertGreater(work.units, 0)
        self.assertGreater(work.attempted_units, work.units)
        self.assertNotIn(2, p.lower_units)

    def test_final_checkpoint_preserves_complete_provisional(self):
        p, error = Progress(), RuntimeError("fixed final checkpoint")
        class FinalFailure(Work):
            def check(self):
                super().check()
                if p.provisional is not None and not p.returned:
                    raise error
        work = FinalFailure(100_000_000, monotonic_ns() + 300_000_000_000)
        with self.assertRaisesRegex(RuntimeError, "fixed final checkpoint"):
            bound(self.problem(), expected_scope=self.scope, work=work, progress=p)
        self.assertIs(p.primary, error)
        self.assertFalse(p.returned)
        self.assertIsNotNone(p.provisional)
        self.assertIs(p.provisional.fixed_p0, p.fixed_result)
        self.assertEqual(len(p.lower_units), 3)
