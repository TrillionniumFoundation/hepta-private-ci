"""Ordinary integration tests; no runner, model, independent oracle, or retry."""
import unittest
from dataclasses import replace
from fractions import Fraction as F
from time import monotonic_ns
from categorical256_ndu_interval_v1 import interval_fixed as fixed
from joint_bounded_score_v1 import leaf
from joint_bounded_score_v1.inherited_work import Work, BudgetStop, OptimizationDeadline
from joint_bounded_dag_v1 import (
    Scope as DagScope, Problem as LegacyProblem, evaluate as legacy_evaluate,
)
from tv104_p256_adapter_v1 import LawScope, CommonDenominatorLaw
from tv104_joint_bounded_dag_v1 import (
    VERSION, Scope, RowBinding, Problem, ScoreLeaf, Chance, TVChance, Progress, evaluate,
)


class IntegrationTests(unittest.TestCase):
    def setUp(self):
        self.dag = DagScope("JOINT_BOUNDED_DAG_V1", leaf.VERSION, "task", "law",
            "objective", "fees", "point", "reports", 0, ("a", "b"), ("m",), (("x", "y"),))
        self.scope = Scope(VERSION, self.dag, "joint-model", "joint-axis",
                           (RowBinding(2, "row2"),))
        self.weights = (F(1, 4), F(3, 4))

    def score(self, name, outcome):
        scope = leaf.Scope(leaf.VERSION, "task", "law", "objective", "fees", "point",
            name, "reports", 0, ("a", "b"), ("m",), ("context",), (("x", "y"),))
        return ScoreLeaf(leaf.Input(scope, (((F(1), F(0)), (F(0), F(1))),),
            (outcome,), self.weights, F(0), (F(1),), 3))

    def law(self, row_id="row2", children=(0, 1), wide=False):
        scope = LawScope(row_id, "joint-model", "objective", "joint-axis", 0, children)
        if wide:
            n, b = 1 << 40, (1 << 64) - 1
            return CommonDenominatorLaw(scope, (n - 1, 1), n, b - 1, b,
                                        n * b, (1, n * b - 1))
        return CommonDenominatorLaw(scope, (1, 0), 1, 0, 1, 1, (1, 0))

    def problem(self, law=None):
        law = self.law() if law is None else law
        return Problem(self.scope, self.weights, F(0), (F(1),), 3,
            (self.score("s0", 0), self.score("s1", 1), TVChance((0, 1), law)),
            (F(0), F(0), F(0)))

    def work(self, limit=100_000_000):
        return Work(limit, monotonic_ns() + 300_000_000_000)

    def rows(self, progress):
        return [entry[2] for entry in progress.admissions if entry[0] == "tv104"]

    def test_wide104_and_mixed_legacy_backup(self):
        law = self.law(wide=True)
        value = self.problem(law)
        value = replace(value, nodes=value.nodes + (Chance((2, 0), (F(1), F(0))),),
                        fees=(F(0), F(0), F(1, 64), F(1, 128)))
        progress, work = Progress(), self.work()
        result = evaluate(value, expected_scope=self.scope, work=work, progress=progress)
        prepared = result.tv_laws[0][1]
        self.assertTrue(progress.returned)
        self.assertIs(result.source, value)
        self.assertIs(value.scope, self.dag)
        self.assertIs(prepared.law, law)
        self.assertEqual((law.denominator.bit_length(), len(result.nodes)), (104, 4))
        self.assertEqual(tuple(index for index, unused in result.tv_laws), (2,))
        self.assertEqual(progress.laws[2], prepared.intervals)
        for numerator, interval in zip(law.numerators, prepared.intervals):
            self.assertLessEqual(interval.lo * law.denominator, numerator * fixed.SCALE)
            self.assertLessEqual(numerator * fixed.SCALE, interval.hi * law.denominator)
            self.assertLessEqual(interval.hi - interval.lo, 1)
        self.assertEqual(progress.laws[3], (fixed.ONE, fixed.ZERO))
        self.assertEqual((progress.completed["leaf_calls"], progress.completed["backups"],
                          progress.completed["tv_row_attempts"],
                          progress.completed["tv_row_returns"]), (2, 2, 1, 1))
        self.assertEqual((progress.fees[2], progress.fees[3]),
            (fixed.Interval(fixed.SCALE // 64, fixed.SCALE // 64),
             fixed.Interval(fixed.SCALE // 128, fixed.SCALE // 128)))
        self.assertLess(result.gradient[0].hi, 0)
        self.assertGreater(result.gradient[1].lo, 0)
        self.assertTrue(-9 * fixed.SCALE <= result.value.lo <= result.value.hi <= 0)
        self.assertLessEqual(work.units, dict(result.planned)["reserved_units_upper_bound"])
        self.assertEqual(self.rows(progress)[0]["progress"].rational_returns, 2)
        self.assertIsNone(result.robust_lower_bound)
        self.assertEqual(result.execution_permission, "DENY_ALL")

    def test_complete_outer_scope_binding(self):
        changes = (
            ("task_id", "other-task"), ("law_id", "other-law"),
            ("objective_id", "other-objective"), ("fee_catalog_id", "other-fees"),
            ("point_id", "other-point"), ("report_version", "other-reports"),
            ("epoch", 1), ("model_ids", ("a", "c")), ("modality_ids", ("other-m",)),
            ("label_axes", (("y", "x"),)),
        )
        for name, changed in changes:
            with self.subTest(field=name):
                binding = replace(self.scope, dag_scope=replace(self.dag, **{name: changed}))
                value, progress = replace(self.problem(), binding=binding), Progress()
                with self.assertRaisesRegex(ValueError, "^WIDE_SCOPE_MISMATCH$"):
                    evaluate(value, expected_scope=self.scope, work=self.work(), progress=progress)
                self.assertEqual((progress.leaf_progress, progress.nodes, self.rows(progress)),
                                 ({}, {}, []))

    def test_row_scope_and_ordered_axis(self):
        base = self.law()
        changes = ({"model_id": "other"}, {"joint_axis_id": "other"},
                   {"epoch": 1}, {"child_ids": (1, 0)})
        for fields in changes:
            with self.subTest(fields=fields):
                law = replace(base, scope=replace(base.scope, **fields))
                progress = Progress()
                with self.assertRaisesRegex(ValueError, "^SCOPE_MISMATCH$"):
                    evaluate(self.problem(law), expected_scope=self.scope,
                             work=self.work(), progress=progress)
                row = self.rows(progress)[0]
                self.assertEqual(row["expected_scope"].child_ids, (0, 1))
                self.assertIs(row["progress"].input_law, law)
                self.assertEqual((row["progress"].rational_attempts, progress.leaves,
                                  progress.completed["backups"]), (0, {}, 0))

    def test_row_catalog_cannot_omit_or_add_nodes(self):
        cases = (((), "MISSING_ROW_BINDING"),
                 ((RowBinding(1, "unused"), RowBinding(2, "row2")), "ROW_BINDING_CATALOG"))
        for rows, code in cases:
            with self.subTest(code=code):
                binding = replace(self.scope, rows=rows)
                value, progress = replace(self.problem(), binding=binding), Progress()
                with self.assertRaisesRegex(ValueError, "^" + code + "$"):
                    evaluate(value, expected_scope=binding, work=self.work(), progress=progress)
                self.assertEqual((self.rows(progress), progress.leaf_progress), ([], {}))

    def test_zero_history_and_wrong_common_denominator(self):
        base = self.law()
        cases = ((replace(base, sample_count=0, counts=(0, 0)), "SAMPLE_COUNT"),
                 (replace(base, denominator=2), "COMMON_DENOMINATOR_PRODUCT"))
        for law, code in cases:
            with self.subTest(code=code):
                progress = Progress()
                with self.assertRaisesRegex(ValueError, "^" + code + "$"):
                    evaluate(self.problem(law), expected_scope=self.scope,
                             work=self.work(), progress=progress)
                self.assertIs(self.rows(progress)[0]["progress"].input_law, law)
                self.assertEqual((progress.completed["tv_row_returns"], progress.leaves), (0, {}))

    def test_later_row_failure_preserves_first_row(self):
        binding = replace(self.scope, rows=(RowBinding(2, "row2"), RowBinding(3, "row3")))
        bad = replace(self.law("row3", (2, 0)), numerators=(0, 0))
        value = self.problem()
        value = replace(value, binding=binding, nodes=value.nodes + (TVChance((2, 0), bad),),
                        fees=value.fees + (F(0),))
        progress, work = Progress(), self.work()
        with self.assertRaisesRegex(ValueError, "^MASS_SUM$") as caught:
            evaluate(value, expected_scope=binding, work=work, progress=progress)
        rows = self.rows(progress)
        self.assertIs(progress.primary, caught.exception)
        self.assertEqual((rows[0]["progress"].returned, rows[1]["progress"].returned),
                         (True, False))
        self.assertEqual(rows[0]["result"].intervals, (fixed.ONE, fixed.ZERO))
        self.assertEqual(progress.laws, {2: (fixed.ONE, fixed.ZERO)})
        self.assertEqual(rows[1]["progress"].mass_prefix, [0, 0])
        self.assertEqual((progress.completed["tv_row_attempts"],
                          progress.completed["tv_row_returns"], progress.leaves), (2, 1, {}))
        self.assertEqual(work.by_kind["tv104.p256_rational"], 20)

    def test_same_work_midrow_deadline_keeps_prefix(self):
        progress = Progress()
        sentinel = OptimizationDeadline("declared mid-row checkpoint")
        class MidRowWork(Work):
            def check(this):
                rows = [entry[2] for entry in progress.admissions if entry[0] == "tv104"]
                if rows and rows[0]["progress"].rational_returns == 1:
                    this.expired = True
                    raise sentinel
                super().check()
        work = MidRowWork(100_000_000, monotonic_ns() + 300_000_000_000)
        work.take("prior_caller_work", 17)
        with self.assertRaises(OptimizationDeadline) as caught:
            evaluate(self.problem(), expected_scope=self.scope, work=work, progress=progress)
        row = self.rows(progress)[0]["progress"]
        self.assertIs(caught.exception, sentinel)
        self.assertIs(progress.primary, sentinel)
        self.assertIs(progress.work, work)
        self.assertEqual(progress.work_before["reserved_units"], 17)
        self.assertEqual(work.by_kind["prior_caller_work"], 17)
        self.assertEqual((row.rational_attempts, row.rational_returns, row.intervals),
                         (1, 1, [fixed.ONE]))
        self.assertEqual((progress.laws, progress.leaves, progress.returned), ({}, {}, False))

    def test_existing_budget_is_not_reset(self):
        progress, work = Progress(), self.work(1)
        work.take("prior_caller_work")
        with self.assertRaises(BudgetStop) as caught:
            evaluate(self.problem(), expected_scope=self.scope, work=work, progress=progress)
        self.assertIs(progress.primary, caught.exception)
        self.assertEqual((work.units, work.attempted_units, progress.leaves), (1, 2, {}))

    def test_final_checkpoint_keeps_provisional(self):
        progress = Progress()
        sentinel = OptimizationDeadline("declared final checkpoint")
        class FinalWork(Work):
            def check(this):
                if progress.provisional is not None:
                    this.expired = True
                    raise sentinel
                super().check()
        work = FinalWork(100_000_000, monotonic_ns() + 300_000_000_000)
        with self.assertRaises(OptimizationDeadline) as caught:
            evaluate(self.problem(), expected_scope=self.scope, work=work, progress=progress)
        self.assertIs(caught.exception, sentinel)
        self.assertIs(progress.primary, sentinel)
        self.assertIsNotNone(progress.primary_traceback)
        self.assertIsNotNone(progress.provisional)
        self.assertEqual((progress.returned, progress.completed["leaf_calls"],
                          progress.completed["backups"]), (False, 2, 1))
        self.assertEqual(len(progress.provisional.tv_laws), 1)

    def test_original_public_entry_and_32bit_gate_unchanged(self):
        value, progress = self.problem(), Progress()
        with self.assertRaisesRegex(ValueError, "^PROBLEM_TYPE$"):
            legacy_evaluate(value, expected_scope=self.dag, work=self.work(), progress=progress)
        wide = self.law(wide=True)
        legacy = LegacyProblem(self.dag, self.weights, F(0), (F(1),), 3,
            (value.nodes[0], value.nodes[1],
             Chance((0, 1), tuple(F(n, wide.denominator) for n in wide.numerators))),
            (F(0), F(0), F(0)))
        progress = Progress()
        with self.assertRaisesRegex(ValueError, "^FRACTION32_BITS$"):
            legacy_evaluate(legacy, expected_scope=self.dag, work=self.work(), progress=progress)
        self.assertEqual(progress.leaf_progress, {})
        legacy = replace(legacy, nodes=(value.nodes[0],), fees=(F(0),))
        progress = Progress()
        result = legacy_evaluate(legacy, expected_scope=self.dag, work=self.work(), progress=progress)
        self.assertEqual(result.value, fixed.Interval(-9 * fixed.SCALE // 16,
                                                       -9 * fixed.SCALE // 16))
        self.assertTrue(progress.returned)
