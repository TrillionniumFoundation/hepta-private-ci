"""Ordinary synthetic tests; no runner, natural data, or independent root oracle."""
import unittest
from dataclasses import replace
from fractions import Fraction as F
from time import monotonic_ns
from categorical256_ndu_interval_v1 import interval_fixed as fixed
from joint_bounded_score_v1 import leaf
from joint_bounded_score_v1.inherited_work import Work, BudgetStop, OptimizationDeadline
from joint_bounded_dag_v1 import Scope, Problem, ScoreLeaf, Chance, Progress, evaluate


class DagTests(unittest.TestCase):
    def setUp(self):
        self.scope = Scope("JOINT_BOUNDED_DAG_V1", leaf.VERSION, "task", "law",
            "objective", "fees", "point", "reports", 0, ("a", "b"), ("m",), (("x", "y"),))
        self.weights = (F(1, 4), F(3, 4))

    def score(self, name, outcome=0):
        s = leaf.Scope(leaf.VERSION, "task", "law", "objective", "fees", "point",
            name, "reports", 0, ("a", "b"), ("m",), ("context",), (("x", "y"),))
        return ScoreLeaf(leaf.Input(s, (((F(1), F(0)), (F(0), F(1))),),
            (outcome,), self.weights, F(0), (F(1),), 3))

    def problem(self, nodes=None, fees=None):
        nodes = (self.score("s0"),) if nodes is None else nodes
        return Problem(self.scope, self.weights, F(0), (F(1),), 3, nodes,
                       (F(0),) * len(nodes) if fees is None else fees)

    def run_problem(self, value):
        p = Progress()
        w = Work(100_000_000, monotonic_ns() + 300_000_000_000)
        result = evaluate(value, expected_scope=self.scope, work=w, progress=p)
        self.assertTrue(p.returned)
        self.assertLessEqual(w.units, dict(result.planned)["reserved_units_upper_bound"])
        return result, p

    def test_exact_signed_leaf_anchor(self):
        result, p = self.run_problem(self.problem())
        scale = fixed.SCALE
        value = fixed.Interval(-9 * scale // 16, -9 * scale // 16)
        plus = fixed.Interval(3 * scale // 4, 3 * scale // 4)
        minus = fixed.Interval(-3 * scale // 4, -3 * scale // 4)
        self.assertEqual((result.value, result.gradient), (value, (plus, minus)))
        self.assertEqual((len(p.leaves), len(p.node_records)), (1, 0))
        self.assertIsNone(result.robust_lower_bound)

    def test_shared_zero_mass_unequal_depth(self):
        nodes = (self.score("s0"), self.score("s1", 1),
                 Chance((0, 1), (F(1), F(0))), Chance((2, 0), (F(1, 2), F(1, 2))))
        result, p = self.run_problem(self.problem(nodes))
        self.assertEqual((len(result.nodes), len(p.leaves), len(p.node_records)), (4, 2, 2))
        self.assertEqual(p.laws[2][1], fixed.ZERO)
        self.assertGreater(result.gradient[0].lo, 0)
        self.assertLess(result.gradient[1].hi, 0)

    def test_zero_utility_and_paid_zero_weight(self):
        self.weights = (F(1), F(0))
        source = replace(self.score("s0").source, eta=(F(0),))
        problem = replace(self.problem((ScoreLeaf(source), Chance((0,), (F(1),)))),
                          eta=(F(0),))
        zero, _ = self.run_problem(problem)
        paid, _ = self.run_problem(replace(problem, fees=(F(0), F(1, 64))))
        self.assertEqual((zero.value, zero.gradient), (fixed.ZERO, (fixed.ZERO, fixed.ZERO)))
        self.assertLess(paid.value.hi, 0)
        self.assertEqual(paid.gradient, (fixed.ZERO, fixed.ZERO))

    def test_bad_law_fails_before_all_leaves(self):
        problem = self.problem((self.score("s0"), Chance((0,), (F(1, 2),))))
        p = Progress()
        with self.assertRaisesRegex(ValueError, "LAW_SUM"):
            evaluate(problem, expected_scope=self.scope,
                     work=Work(100_000_000, monotonic_ns() + 300_000_000_000), progress=p)
        self.assertEqual((p.leaf_progress, p.nodes), ({}, {}))

    def test_same_context_conflict_is_not_a_new_report(self):
        other = self.score("s1", 1)
        other = ScoreLeaf(replace(other.source, predictions=(
            ((F(0), F(1)), (F(1), F(0))),)))
        problem = self.problem((self.score("s0"), other,
                                Chance((0, 1), (F(1, 2), F(1, 2)))))
        p = Progress()
        with self.assertRaisesRegex(ValueError, "CONTEXT_REPORT_MISMATCH"):
            evaluate(problem, expected_scope=self.scope,
                     work=Work(100_000_000, monotonic_ns() + 300_000_000_000), progress=p)
        self.assertEqual((p.leaf_progress, p.nodes), ({}, {}))

    def test_fee_cap_and_bool_child_before_leaf_calls(self):
        nodes = (self.score("s0"), Chance((0,), (F(1),)))
        bad_fee = self.problem(nodes, (F(0), F(1, 16)))
        bad_child = self.problem((nodes[0], Chance((True,), (F(1),))))
        for problem, code in ((bad_fee, "FEE_CAP"), (bad_child, "CHILD_INDEX")):
            with self.subTest(code=code):
                p = Progress()
                with self.assertRaisesRegex(ValueError, code):
                    evaluate(problem, expected_scope=self.scope,
                        work=Work(100_000_000, monotonic_ns() + 300_000_000_000), progress=p)
                self.assertEqual(p.leaf_progress, {})

    def test_existing_budget_is_not_reset(self):
        work, p = Work(1, monotonic_ns() + 300_000_000_000), Progress()
        work.take("prior_caller_work")
        with self.assertRaises(BudgetStop) as caught:
            evaluate(self.problem(), expected_scope=self.scope, work=work, progress=p)
        self.assertIs(p.primary, caught.exception)
        self.assertEqual((work.units, work.attempted_units, p.leaves), (1, 2, {}))

    def test_final_checkpoint_keeps_provisional_and_original(self):
        p = Progress()
        sentinel = OptimizationDeadline("synthetic final-check exception")
        class FinalWork(Work):
            def check(self):
                if p.provisional is not None:
                    self.expired = True
                    raise sentinel
                super().check()
        work = FinalWork(100_000_000, monotonic_ns() + 300_000_000_000)
        with self.assertRaises(OptimizationDeadline) as caught:
            evaluate(self.problem(), expected_scope=self.scope, work=work, progress=p)
        self.assertIs(caught.exception, sentinel)
        self.assertIs(p.primary, sentinel)
        self.assertIsNotNone(p.primary_traceback)
        self.assertIsNotNone(p.provisional)
        self.assertFalse(p.returned)
