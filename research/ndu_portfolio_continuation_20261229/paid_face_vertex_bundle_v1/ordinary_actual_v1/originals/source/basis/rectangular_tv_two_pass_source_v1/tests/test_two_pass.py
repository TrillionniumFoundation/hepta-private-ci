"""Ordinary assertions for the single-model API; no comparison evaluator or oracle."""
import unittest
from dataclasses import replace
from fractions import Fraction as F
from time import monotonic_ns
from categorical256_ndu_interval_v1 import interval_fixed as f
from joint_bounded_score_v1 import leaf
from joint_bounded_score_v1.inherited_work import Work, BudgetStop
from joint_bounded_dag_v1 import Scope as DagScope
from joint_bounded_dag_v1.tracing import Trace, TracedArithmetic
from tv104_p256_adapter_v1 import LawScope, CommonDenominatorLaw
from tv104_joint_bounded_dag_v1 import VERSION, Scope, RowBinding, Problem, ScoreLeaf, Chance, TVChance
from rectangular_tv_two_pass_v1 import evaluate, Progress
from rectangular_tv_two_pass_v1.lower import inverse_envelope


class TwoPassTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.deadline_ns = monotonic_ns() + 300_000_000_000

    def problem(self, shared=False, fixed=False):
        weights = (F(1), F(0))
        dag = DagScope("JOINT_BOUNDED_DAG_V1", leaf.VERSION, "task", "law",
            "objective", "fees", "point", "reports", 0, ("a", "b"), ("m",), (("x", "y"),))
        rows = () if fixed else (RowBinding(2, "r2"),)
        if shared:
            rows += (RowBinding(3, "r3"),)
        binding = Scope(VERSION, dag, "model", "joint-axis", rows)
        nodes = []
        for y in range(2):
            scope = leaf.Scope(leaf.VERSION, "task", "law", "objective", "fees",
                "point", "s" + str(y), "reports", 0, ("a", "b"), ("m",),
                ("context",), (("x", "y"),))
            nodes.append(ScoreLeaf(leaf.Input(scope, (((F(1), F(0)), (F(0), F(1))),),
                                            (y,), weights, F(0), (F(1),), 3)))

        def row(index, children, counts):
            scope = LawScope("r" + str(index), "model", "objective", "joint-axis", 0, children)
            return TVChance(children, CommonDenominatorLaw(scope, counts, 2, 1, 4, 8,
                                                           tuple(4 * c for c in counts)))

        nodes.append(Chance((0, 1), (F(1, 2), F(1, 2))) if fixed else row(2, (0, 1), (1, 1)))
        if shared:
            nodes.append(row(3, (2, 0), (2, 0)))
        return Problem(binding, weights, F(0), (F(1),), 3, tuple(nodes),
                       (F(0), F(0)) + (F(1, 64),) * (len(nodes) - 2))

    def work(self, cls=Work):
        return cls(100_000_000, self.deadline_ns)

    def run_one(self, source):
        p, work = Progress(), self.work()
        out = evaluate(source, expected_scope=source.binding, epsilon=F(0),
                       work=work, progress=p)
        self.assertTrue(p.returned)
        self.assertIs(out.original_source, source)
        self.assertIs(out.point.source, out.model)
        self.assertIs(out.model.fees, source.fees)
        self.assertIs(out.model.weights, source.weights)
        self.assertEqual(out.face.indices, (0, 1))
        self.assertEqual(out.face.weights, (F(1), F(0)))
        self.assertEqual(p.completed["leaf_calls"], 2)
        self.assertEqual(p.completed["complete_models_completed"], 1)
        self.assertEqual(dict(out.planned)["nominal_full_evaluator_calls"], 0)
        self.assertEqual(out.thin_reserved_units, dict(out.planned)["thin_reserved_exact"])
        self.assertLessEqual(work.units - out.work_before["reserved_units"],
                             dict(out.planned)["reserved_units_upper_bound"])
        self.assertEqual(work.by_kind["gap22_two_pass_reserved"], 128)
        self.assertIs(out.gap.source, p.gap_input)
        self.assertEqual(out.gap.source.value_lower, F(out.lower_nodes[-1], f.SCALE))
        self.assertEqual(out.gap.source.gradient_lower,
                         tuple(F(x.lo, f.SCALE) for x in out.point.gradient))
        self.assertIsNone(out.two_model_minimum_gap)
        self.assertIsNone(out.global_policy_gap)
        for index, record in out.lower_records:
            self.assertEqual(record["inverse"].lo, record["point_inverse"].lo)
            self.assertLessEqual(record["point_inverse"].hi, record["inverse"].hi)
            self.assertEqual(out.lower_nodes[index], record["inverse"].lo)
        return out, p, work

    def test_single_complete_model_retains_paid_zero_and_shared_leaves(self):
        out, p, work = self.run_one(self.problem())
        self.assertEqual(out.row_selections[0].prepared_law.numerators, (2, 6))
        self.assertEqual(out.nominal_rows[0][1].law.numerators, (4, 4))
        self.assertEqual((p.completed["lower_point_returns"], p.completed["backups"]), (1, 1))
        self.assertEqual(work.by_kind["lower_inverse_point_reserved"], 100_000)
        self.assertEqual(work.by_kind["inverse_reserved"], 200_000)
        self.assertEqual(out.gap.value_upper, F(0))
        self.assertGreater(out.point.gradient[1].lo, 2 * f.SCALE // 3)

    def test_shared_node_zero_axis_and_unequal_depth_keep_all_rows(self):
        out, p, work = self.run_one(self.problem(shared=True))
        self.assertEqual(tuple(x.node_index for x in out.row_selections), (2, 3))
        self.assertEqual(tuple(i for i, _ in out.point.tv_laws), (2, 3))
        self.assertEqual(out.nominal_rows[1][1].law.numerators, (8, 0))
        self.assertEqual(out.model.nodes[3].children, (2, 0))
        self.assertEqual((p.completed["leaf_calls"], p.completed["backups"]), (2, 2))
        self.assertTrue(all(out.point.leaves[i][1] is p.leaves[i] for i in (0, 1)))

    def test_fixed_only_graph_still_evaluates_one_complete_model(self):
        out, p, work = self.run_one(self.problem(fixed=True))
        self.assertEqual(out.row_selections, ())
        self.assertEqual(out.nominal_rows, ())
        self.assertEqual(out.point.tv_laws, ())
        self.assertEqual(p.completed["extrema_attempts"], 0)
        self.assertEqual(p.completed["backups"], 1)

    def test_illegal_nominal_row_is_rejected_before_any_leaf(self):
        source = self.problem()
        node = source.nodes[2]
        invalid = TVChance(node.children, replace(node.law, numerators=(8, 0)))
        source = replace(source, nodes=source.nodes[:2] + (invalid,))
        p, work = Progress(), self.work()
        with self.assertRaisesRegex(ValueError, "OUTSIDE_DECLARED_TV_BALL"):
            evaluate(source, expected_scope=source.binding, epsilon=F(0),
                     work=work, progress=p)
        self.assertIsNotNone(p.primary)
        self.assertEqual(p.completed["tv_row_attempts"], 1)
        self.assertEqual(p.completed["tv_row_returns"], 0)
        row_progress = p.admissions[-1][2]["progress"]
        self.assertEqual(row_progress.phase, "tv_membership")
        self.assertEqual(row_progress.rational_attempts, 0)
        self.assertEqual(p.completed["leaf_attempts"], 0)
        self.assertEqual(p.leaves, {})
        self.assertIsNone(p.model)

    def test_budget_before_complete_pass_keeps_all_selected_rows(self):
        source, p = self.problem(), Progress()
        class StopBefore(Work):
            def take(self, kind, units=1):
                if kind == "bounded_dag.two_pass_complete_model_begin":
                    self.limit = self.units
                return super().take(kind, units)
        with self.assertRaises(BudgetStop):
            evaluate(source, expected_scope=source.binding, epsilon=F(0),
                     work=self.work(StopBefore), progress=p)
        self.assertIsNotNone(p.model)
        self.assertEqual(len(p.row_selections), 1)
        self.assertEqual(p.completed["lower_backups"], 1)
        self.assertEqual(p.completed["complete_models_attempted"], 0)
        self.assertIsNone(p.point)
        self.assertIsNone(p.gap_work)

    def test_late_point_cancel_keeps_the_returned_point_and_library_work(self):
        source, p, error = self.problem(), Progress(), RuntimeError("point outer check")
        class LatePoint(Work):
            def check(self):
                super().check()
                record = p.lower_records.get(2)
                if record is not None and record["point_inverse"] is not None and record["inverse"] is None:
                    raise error
        work = self.work(LatePoint)
        with self.assertRaisesRegex(RuntimeError, "point outer check"):
            evaluate(source, expected_scope=source.binding, epsilon=F(0), work=work, progress=p)
        self.assertIs(p.primary, error)
        self.assertTrue(p.last_atomic["completed"])
        self.assertIs(p.last_atomic["result"], p.lower_records[2]["point_inverse"])
        self.assertEqual(p.completed["lower_point_returns"], 1)
        self.assertEqual(p.completed["lower_backups"], 0)
        self.assertEqual(work.library_observed["elementary.inverse_calls"], 1)
        self.assertFalse(p.returned)

    def test_outer_gap_cancel_keeps_a_complete_returned_gap(self):
        source, p, error = self.problem(), Progress(), RuntimeError("gap outer check")
        class LateGap(Work):
            def check(self):
                super().check()
                if p.gap_result is not None and not p.gap_outer_completed:
                    raise error
        with self.assertRaisesRegex(RuntimeError, "gap outer check"):
            evaluate(source, expected_scope=source.binding, epsilon=F(0),
                     work=self.work(LateGap), progress=p)
        self.assertIs(p.primary, error)
        self.assertIs(p.point.source, p.model)
        self.assertEqual(p.gap_work.public_returns, 1)
        self.assertIs(p.gap_result, p.gap_work.provisional_result)
        self.assertTrue(p.last_atomic["completed"])
        self.assertFalse(p.returned)

    def test_composite_final_cancel_keeps_the_complete_provisional_result(self):
        source, p, error = self.problem(), Progress(), RuntimeError("composite outer check")
        class LateReturn(Work):
            def check(self):
                super().check()
                if p.provisional is not None and not p.returned:
                    raise error
        with self.assertRaisesRegex(RuntimeError, "composite outer check"):
            evaluate(source, expected_scope=source.binding, epsilon=F(0),
                     work=self.work(LateReturn), progress=p)
        self.assertIs(p.primary, error)
        self.assertIs(p.provisional.point, p.point)
        self.assertIs(p.provisional.gap, p.gap_result)
        self.assertEqual(p.thin_reserved_units, p.planned["thin_reserved_exact"])
        self.assertFalse(p.returned)

    def test_invalid_full_rhs_upper_precedes_every_point_inverse_call(self):
        p, work, record = Progress(), self.work(), {}
        arithmetic = TracedArithmetic(Trace(work, p))
        with self.assertRaisesRegex(ValueError, "FULL_RHS_DOMAIN"):
            inverse_envelope(f.Interval(-1, 1), f.ONE, arithmetic, p, record)
        self.assertEqual(record, {})
        self.assertNotIn("lower_inverse_point_reserved", work.by_kind)
        self.assertNotIn("elementary.inverse_calls", work.library_observed)


if __name__ == "__main__":
    unittest.main()
