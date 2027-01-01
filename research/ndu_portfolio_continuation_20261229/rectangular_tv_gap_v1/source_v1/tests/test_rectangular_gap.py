"""Ordinary composition tests: no independent runner, training or numerical oracle."""
import unittest
from fractions import Fraction as F
from dataclasses import replace
from time import monotonic_ns
from categorical256_ndu_interval_v1 import interval_fixed as fixed
from joint_bounded_score_v1 import leaf
from joint_bounded_score_v1.inherited_work import Work, BudgetStop
from joint_bounded_dag_v1 import Scope as DagScope
from tv104_p256_adapter_v1 import LawScope, CommonDenominatorLaw
from tv104_joint_bounded_dag_v1 import VERSION, Scope, RowBinding, Problem, ScoreLeaf, TVChance
from rectangular_tv_gap_v1 import evaluate, Progress


class RectangularGapTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.deadline_ns = monotonic_ns() + 300_000_000_000

    def problem(self, weights=(F(1), F(0)), paid=3, model="joint-model"):
        names = ("a", "b", "c", "d")[:len(weights)]
        dag = DagScope("JOINT_BOUNDED_DAG_V1", leaf.VERSION, "task", "law",
            "objective", "fees", "point", "reports", 0, names, ("m",), (("x", "y"),))
        binding = Scope(VERSION, dag, model, "joint-axis", (RowBinding(2, "row2"),))
        table = ((F(1), F(0)), (F(3, 4), F(1, 4)),
                 (F(0), F(1)), (F(1, 2), F(1, 2)))[:len(weights)]
        leaves = []
        for outcome in range(2):
            scope = leaf.Scope(leaf.VERSION, "task", "law", "objective", "fees",
                "point", "s" + str(outcome), "reports", 0, names, ("m",),
                ("context",), (("x", "y"),))
            leaves.append(ScoreLeaf(leaf.Input(scope, (table,), (outcome,),
                                               weights, F(0), (F(1),), paid)))
        row_scope = LawScope("row2", model, "objective", "joint-axis", 0, (0, 1))
        law = CommonDenominatorLaw(row_scope, (1, 1), 2, 1, 4, 8, (4, 4))
        return Problem(binding, weights, F(0), (F(1),), paid,
                       tuple(leaves) + (TVChance((0, 1), law),), (F(0), F(0), F(1, 64)))

    def work(self, cls=Work):
        return cls(100_000_000, self.deadline_ns)

    def run_one(self, value, epsilon=F(0)):
        p, work = Progress(), self.work()
        out = evaluate(value, expected_scope=value.binding,
                       epsilon=epsilon, work=work, progress=p)
        self.assertTrue(p.returned)
        self.assertIs(out.bound, p.bound_result)
        self.assertIs(out.bound.source, value)
        self.assertIs(out.gap.source, p.gap_input)
        self.assertIs(p.bound_progress.work, work)
        self.assertEqual(out.gap.inner_error_upper, out.bound.inner_gap)
        self.assertEqual(p.gap_work.deadline_ns,
                         min(work.deadline_ns, p.gap_work.started_ns + 5_000_000_000))
        self.assertEqual(p.gap_work.completed, dict(out.planned)["gap_steps"])
        self.assertEqual(p.gap_work.checkpoint_completed, dict(out.planned)["gap_checkpoints"])
        self.assertEqual(work.by_kind["gap22_reserved"], 128)
        self.assertLessEqual(work.units, dict(out.planned)["reserved_units_upper_bound"])
        self.assertIsNone(out.global_policy_gap)
        self.assertIsNone(out.calibration_coverage)
        self.assertEqual(dict(out.gap_accounting)["status"], "RETURNED")
        return out, p, work

    def test_all_paid_zero_is_retained(self):
        out, p, work = self.run_one(self.problem())
        self.assertEqual(out.face.indices, (0, 1))
        self.assertEqual(out.face.weights, (F(1), F(0)))
        self.assertEqual(len(out.gap.vertices), 2)
        self.assertEqual(out.gap.source.payoff_range, F(9))
        self.assertEqual(out.gap.source.value_lower, F(out.bound.lower_units, fixed.SCALE))

    def test_sparse_paid_face_keeps_fee_and_truncated_domain(self):
        value = self.problem((F(1, 4), F(0), F(3, 4)), 5)
        out, p, work = self.run_one(value, F(1, 8))
        self.assertEqual((out.face.indices, out.face.model_ids), ((0, 2), ("a", "c")))
        self.assertEqual(out.face.full_weights, value.weights)
        self.assertEqual(out.face.paid_mask, 5)
        self.assertEqual(out.bound.source.fees, (F(0), F(0), F(1, 64)))
        self.assertEqual(out.face.epsilon, F(1, 8))
        self.assertEqual(out.gap.source.gradient_lower,
            tuple(F(out.bound.fixed_gradient[i].lo, fixed.SCALE) for i in (0, 2)))

    def test_single_paid_coordinate_keeps_nonzero_inner_error(self):
        out, p, work = self.run_one(self.problem((F(0), F(1), F(0)), 2), F(1))
        self.assertEqual(out.face.indices, (1,))
        self.assertEqual(out.gap.support_upper, 0)
        self.assertGreater(out.gap.inner_error_upper, 0)
        self.assertEqual(out.gap.gap_upper, out.bound.inner_gap)

    def test_paid_zero_cannot_be_removed_to_satisfy_epsilon(self):
        value, p = self.problem(), Progress()
        with self.assertRaisesRegex(ValueError, "PAID_FACE_EPSILON"):
            evaluate(value, expected_scope=value.binding,
                     epsilon=F(1, 8), work=self.work(), progress=p)
        self.assertIsNotNone(p.bound_result)
        self.assertIsNone(p.gap_work)
        self.assertFalse(p.returned)

    def test_wide_ascii_label_is_not_silently_normalized(self):
        value, p = self.problem(model="joint model"), Progress()
        with self.assertRaisesRegex(ValueError, "GAP_MODEL_LABEL"):
            evaluate(value, expected_scope=value.binding,
                     epsilon=F(0), work=self.work(), progress=p)
        self.assertEqual(p.bound_result.expected_scope.joint_model_id, "joint model")
        self.assertIsNone(p.gap_input)

    def test_original_scope_failure_is_preserved(self):
        value, p = self.problem(), Progress()
        expected = replace(value.binding,
                           dag_scope=replace(value.scope, objective_id="other"))
        with self.assertRaisesRegex(ValueError, "WIDE_SCOPE_MISMATCH"):
            evaluate(value, expected_scope=expected,
                     epsilon=F(0), work=self.work(), progress=p)
        self.assertIs(p.primary, p.bound_progress.primary)
        self.assertIsNone(p.bound_result)
        self.assertIsNone(p.gap_work)

    def test_shared_budget_refuses_before_constructing_gap_work(self):
        class BudgetAtGap(Work):
            def take(self, kind, units=1):
                if kind == "gap22_reserved":
                    self.limit = self.units + 127
                return super().take(kind, units)
        value, p, work = self.problem(), Progress(), self.work(BudgetAtGap)
        with self.assertRaises(BudgetStop):
            evaluate(value, expected_scope=value.binding,
                     epsilon=F(0), work=work, progress=p)
        self.assertIsNotNone(p.bound_result)
        self.assertIsNotNone(p.gap_input)
        self.assertIsNone(p.gap_work)
        self.assertEqual(p.completed["gap_public_attempts"], 0)
        self.assertGreater(work.units, p.bound_result.work_snapshot["reserved_units"])
        self.assertGreaterEqual(work.attempted_units - work.units, 128)

    def test_gap_final_hook_preserves_local_provisional(self):
        value, p, error = self.problem(), Progress(), RuntimeError("gap final hook")
        class FinalHook(Work):
            def check(self):
                super().check()
                if (p.gap_work is not None and p.gap_work.provisional_result is not None
                        and p.gap_work.public_returns == 0 and p.gap_work.status == "ENTERED"):
                    raise error
        with self.assertRaisesRegex(RuntimeError, "gap final hook"):
            evaluate(value, expected_scope=value.binding,
                     epsilon=F(0), work=self.work(FinalHook), progress=p)
        self.assertIs(p.primary, error)
        self.assertIs(p.gap_work.primary, error)
        self.assertIsNotNone(p.gap_work.provisional_result)
        self.assertEqual((p.gap_work.status, p.gap_work.public_returns), ("FAILED", 0))
        self.assertIsNone(p.gap_result)
        self.assertFalse(p.returned)

    def test_outer_check_after_local_return_preserves_complete_result(self):
        value, p, error = self.problem(), Progress(), RuntimeError("outer after gap")
        class AfterGap(Work):
            def check(self):
                super().check()
                if p.gap_result is not None and not p.gap_outer_completed:
                    raise error
        with self.assertRaisesRegex(RuntimeError, "outer after gap"):
            evaluate(value, expected_scope=value.binding,
                     epsilon=F(0), work=self.work(AfterGap), progress=p)
        self.assertIs(p.primary, error)
        self.assertEqual((p.gap_work.status, p.gap_work.public_returns), ("RETURNED", 1))
        self.assertIs(p.gap_result, p.gap_work.provisional_result)
        self.assertTrue(p.last_atomic["completed"])
        self.assertFalse(p.gap_outer_completed)
        self.assertFalse(p.returned)

    def test_combined_final_checkpoint_preserves_provisional(self):
        value, p, error = self.problem(), Progress(), RuntimeError("combined final")
        class FinalReturn(Work):
            def check(self):
                super().check()
                if p.provisional is not None and not p.returned:
                    raise error
        with self.assertRaisesRegex(RuntimeError, "combined final"):
            evaluate(value, expected_scope=value.binding,
                     epsilon=F(0), work=self.work(FinalReturn), progress=p)
        self.assertIs(p.primary, error)
        self.assertIs(p.provisional.gap, p.gap_result)
        self.assertTrue(p.gap_outer_completed)
        self.assertFalse(p.returned)

    def test_bool_epsilon_rejects_before_bound(self):
        value, p = self.problem(), Progress()
        with self.assertRaisesRegex(ValueError, "GAP_EPSILON_TYPE"):
            evaluate(value, expected_scope=value.binding,
                     epsilon=True, work=self.work(), progress=p)
        self.assertIsNone(p.bound_progress)
        self.assertEqual(p.completed["bound_attempts"], 0)
        self.assertIsNone(p.gap_work)


if __name__ == "__main__":
    unittest.main()
