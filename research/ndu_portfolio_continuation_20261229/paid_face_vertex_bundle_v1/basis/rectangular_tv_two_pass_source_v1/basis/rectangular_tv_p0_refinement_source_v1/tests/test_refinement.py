"""Ordinary complete-model refinement checks; no new runner or oracle."""
import unittest
from fractions import Fraction as F
from time import monotonic_ns
from joint_bounded_score_v1 import leaf
from joint_bounded_score_v1.inherited_work import Work, BudgetStop
from joint_bounded_dag_v1 import Scope as DagScope
from tv104_p256_adapter_v1 import LawScope, CommonDenominatorLaw
from tv104_joint_bounded_dag_v1 import VERSION, Scope, RowBinding, Problem, ScoreLeaf, Chance, TVChance
from rectangular_tv_p0_refinement_v1 import evaluate, Progress


class RefinementTests(unittest.TestCase):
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
        out = evaluate(source, expected_scope=source.binding,
                       epsilon=F(0), work=work, progress=p)
        self.assertTrue(p.returned)
        self.assertIs(out.points[0].evaluation, out.baseline.bound.fixed_p0)
        self.assertIs(out.points[1].evaluation, p.reevaluation)
        self.assertIs(p.reevaluation.source, out.model.problem)
        self.assertIs(p.reevaluation_progress.work, work)
        for point in out.points:
            self.assertEqual(point.gap.source.value_lower, out.baseline.gap.source.value_lower)
            self.assertIs(point.evaluation.source.weights, source.weights)
            self.assertIs(point.evaluation.source.fees, source.fees)
        self.assertEqual(out.inner_error, min(x.gap.inner_error_upper for x in out.points))
        self.assertEqual(out.gap_upper, min(x.gap.gap_upper for x in out.points))
        self.assertEqual(out.value_upper, out.points[out.gap_selected_index].gap.value_upper)
        self.assertEqual(work.by_kind["gap22_reserved"], 128)
        self.assertEqual(work.by_kind["gap22_refined_reserved"], 128)
        self.assertLessEqual(work.units, dict(out.planned)["reserved_units_upper_bound"])
        self.assertIsNone(out.global_policy_gap)
        self.assertEqual(tuple(row[2] for row in out.lower_enclosures),
                         out.baseline.bound.lower_nodes)
        self.assertTrue(all(row[2] <= row[3] for row in out.lower_enclosures))
        return out, p, work

    def test_real_reestimation_keeps_different_selections_separate(self):
        out, p, work = self.run_one(self.problem())
        self.assertEqual(out.model.row_selections[0].prepared_law.numerators, (2, 6))
        self.assertEqual((out.inner_selected_index, out.gap_selected_index), (1, 0))
        self.assertLess(out.points[1].evaluation.value.hi, out.points[0].evaluation.value.hi)
        self.assertNotEqual(out.points[1].evaluation.gradient, out.points[0].evaluation.gradient)
        self.assertEqual(tuple(x.gap.value_upper for x in out.points), (F(0), F(0)))
        self.assertEqual(p.reevaluation_progress.completed["leaf_calls"], 2)
        self.assertEqual(p.completed["reevaluation_returns"], 1)

    def test_all_rows_shared_node_zero_axis_and_unequal_depth(self):
        source = self.problem(shared=True)
        out, p, work = self.run_one(source)
        self.assertEqual(tuple(x.node_index for x in out.model.row_selections), (2, 3))
        self.assertEqual(tuple(i for i, _ in p.reevaluation.tv_laws), (2, 3))
        for index in (0, 1):
            self.assertIs(out.model.problem.nodes[index], source.nodes[index])
        for row in out.model.row_selections:
            node = out.model.problem.nodes[row.node_index]
            self.assertEqual(node.children, source.nodes[row.node_index].children)
            self.assertIs(node.law, row.prepared_law)
            self.assertEqual(node.law.counts, row.original_law.counts)
            self.assertEqual(len(node.law.numerators), len(node.children))
        self.assertEqual(out.model.row_selections[1].original_law.numerators, (8, 0))
        self.assertEqual(p.reevaluation_progress.completed["backups"], 2)

    def test_fixed_only_graph_is_wholly_reestimated_and_ties_keep_original(self):
        out, p, work = self.run_one(self.problem(fixed=True))
        self.assertEqual(out.model.row_selections, ())
        self.assertEqual(out.points[0].evaluation.value, out.points[1].evaluation.value)
        self.assertEqual(out.points[0].evaluation.gradient, out.points[1].evaluation.gradient)
        self.assertEqual((out.inner_selected_index, out.gap_selected_index), (0, 0))

    def test_budget_before_new_P0_keeps_complete_baseline_and_model(self):
        class StopBefore(Work):
            def take(self, kind, units=1):
                if kind == "bounded_dag.refine_complete_P0":
                    self.limit = self.units
                return super().take(kind, units)
        source, p = self.problem(), Progress()
        with self.assertRaises(BudgetStop):
            evaluate(source, expected_scope=source.binding,
                     epsilon=F(0), work=self.work(StopBefore), progress=p)
        self.assertIsNotNone(p.baseline)
        self.assertIsNotNone(p.model)
        self.assertEqual(p.completed["reevaluation_attempts"], 0)
        self.assertFalse(p.reevaluation_progress.entered)

    def test_budget_during_new_P0_keeps_leaf_prefix(self):
        source, p = self.problem(), Progress()
        class StopAfterLeaf(Work):
            def take(self, kind, units=1):
                if (p.reevaluation_progress is not None
                        and p.reevaluation_progress.completed.get("leaf_calls", 0) == 1):
                    self.limit = self.units
                return super().take(kind, units)
        with self.assertRaises(BudgetStop):
            evaluate(source, expected_scope=source.binding,
                     epsilon=F(0), work=self.work(StopAfterLeaf), progress=p)
        self.assertIsNotNone(p.baseline)
        self.assertIs(p.primary, p.reevaluation_progress.primary)
        self.assertEqual(len(p.reevaluation_progress.leaves), 1)
        self.assertIsNone(p.reevaluation)
        self.assertIsNone(p.gap_work)

    def test_new_Gap_final_hook_retains_new_complete_model(self):
        source, p, error = self.problem(), Progress(), RuntimeError("refined final hook")
        class LocalFinal(Work):
            def check(self):
                super().check()
                if (p.gap_work is not None and p.gap_work.provisional_result is not None
                        and p.gap_work.status == "ENTERED"):
                    raise error
        with self.assertRaisesRegex(RuntimeError, "refined final hook"):
            evaluate(source, expected_scope=source.binding,
                     epsilon=F(0), work=self.work(LocalFinal), progress=p)
        self.assertIs(p.primary, error)
        self.assertIs(p.reevaluation.source, p.model.problem)
        self.assertEqual(p.gap_work.public_returns, 0)
        self.assertIsNotNone(p.gap_work.provisional_result)

    def test_outer_after_new_Gap_retains_returned_pair(self):
        source, p, error = self.problem(), Progress(), RuntimeError("refined outer")
        class OuterFinal(Work):
            def check(self):
                super().check()
                if p.gap_result is not None and not p.gap_outer_completed:
                    raise error
        with self.assertRaisesRegex(RuntimeError, "refined outer"):
            evaluate(source, expected_scope=source.binding,
                     epsilon=F(0), work=self.work(OuterFinal), progress=p)
        self.assertIs(p.primary, error)
        self.assertEqual(p.gap_work.public_returns, 1)
        self.assertIs(p.gap_result, p.gap_work.provisional_result)
        self.assertTrue(p.last_atomic["completed"])
        self.assertFalse(p.returned)

    def test_composite_final_retains_both_pairs(self):
        source, p, error = self.problem(), Progress(), RuntimeError("refinement final")
        class CompositeFinal(Work):
            def check(self):
                super().check()
                if p.provisional is not None and not p.returned:
                    raise error
        with self.assertRaisesRegex(RuntimeError, "refinement final"):
            evaluate(source, expected_scope=source.binding,
                     epsilon=F(0), work=self.work(CompositeFinal), progress=p)
        self.assertIs(p.primary, error)
        self.assertEqual(len(p.provisional.points), 2)
        self.assertIs(p.provisional.points[1].evaluation, p.reevaluation)
        self.assertFalse(p.returned)


if __name__ == "__main__":
    unittest.main()
