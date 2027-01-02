"""Eight ordinary methods: actual owned points; no independent numerical oracle."""
import unittest
from dataclasses import replace
from fractions import Fraction as F
from time import monotonic_ns
from joint_bounded_score_v1 import leaf
from joint_bounded_score_v1.inherited_work import Work, BudgetStop
from joint_bounded_dag_v1 import Scope as DagScope
from tv104_p256_adapter_v1 import LawScope, CommonDenominatorLaw
from tv104_joint_bounded_dag_v1 import VERSION, Scope, RowBinding, Problem, ScoreLeaf, TVChance
from paid_face_vertex_bundle_v1 import evaluate, Query, Progress


class VertexBundleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.deadline_ns = monotonic_ns() + 300_000_000_000

    def source(self, k=2, mask=None, tv=False):
        mask = (1 << k) - 1 if mask is None else mask
        weights = tuple(F(int(i == 0)) for i in range(k))
        ids, labels = tuple("m" + str(i) for i in range(k)), tuple("y" + str(i) for i in range(k + 1))
        dag = DagScope("JOINT_BOUNDED_DAG_V1", leaf.VERSION, "task", "law",
            "objective", "fees", "base", "reports", 0, ids, ("modality",), (labels,))
        binding = Scope(VERSION, dag, "model", "axis", (RowBinding(2, "row"),) if tv else ())
        table = tuple((F(1, 2),) + tuple(F(int(i == j), 2) for j in range(k)) for i in range(k))
        outcomes = (1, 2) if tv else (0,)
        nodes = []
        for y in outcomes:
            scope = leaf.Scope(leaf.VERSION, "task", "law", "objective", "fees",
                "base", "scenario" + str(y), "reports", 0, ids, ("modality",),
                ("context",), (labels,))
            nodes.append(ScoreLeaf(leaf.Input(scope, (table,), (y,), weights,
                                             F(0), (F(1),), mask)))
        if tv:
            law = CommonDenominatorLaw(LawScope("row", "model", "objective", "axis", 0, (0, 1)),
                                       (1, 1), 2, 1, 4, 8, (4, 4))
            nodes.append(TVChance((0, 1), law))
        return Problem(binding, weights, F(0), (F(1),), mask, tuple(nodes),
                       tuple(F(1, 64) if tv and i == 2 else F(0) for i in range(len(nodes))))

    def work(self, cls=Work):
        return cls(100_000_000, self.deadline_ns)

    def call(self, source, weights, epsilon=F(0), work=None, progress=None):
        p, w = progress or Progress(), work or self.work()
        queries = tuple(Query(row, "point" + str(i)) for i, row in enumerate(weights))
        result = evaluate(source, expected_scope=source.binding, epsilon=epsilon,
                          queries=queries, work=w, progress=p)
        self.assertTrue(p.returned)
        self.assertEqual(result.thin_reserved_units, sum(x["reservation"] for x in p.stages))
        self.assertTrue(all(x["returned"] and x["attempted"] <= x["reservation"] for x in p.stages))
        self.assertTrue(all(result.upper <= x.gap.value_upper and result.gap <= x.gap.gap_upper
                            for x in result.points))
        self.assertIsNone(result.global_policy_gap)
        return result, p, w

    def test_two_cuts_strictly_improve_then_center_closes_gap(self):
        source, work = self.source(), self.work()
        rows = ((F(0), F(1)), (F(1), F(0)))
        first, _, _ = self.call(source, rows, work=work)
        self.assertEqual((first.lower, first.scalar_upper, first.upper, first.gap),
                         (F(-1, 4), F(0), F(-1, 8), F(1, 8)))
        second, _, _ = self.call(source, rows + ((F(1, 2), F(1, 2)),), work=work)
        self.assertEqual((second.lower, second.upper, second.gap, second.selected_point),
                         (F(-3, 16), F(-3, 16), F(0), 2))
        self.assertEqual(second.work_before["reserved_units"], first.work_after["reserved_units"])

    def test_four_coordinates_eight_points_complete_494_bases(self):
        rows = tuple(tuple(F(int(i == j)) for j in range(4)) for i in range(4)) * 2
        result, p, _ = self.call(self.source(4), rows)
        self.assertEqual((p.point_attempts, p.lp_state["total_bases"],
                          p.lp_state["completed_bases"]), (8, 494, 494))
        self.assertEqual((result.lower, result.upper, result.gap),
                         (F(-1, 4), F(-1, 16), F(3, 16)))
        self.assertTrue(any(row["status"] == "SINGULAR" for row in result.basis_records))

    def test_paid_zero_noncontiguous_face_and_full_epsilon_domain(self):
        source = self.source(3, mask=5)
        result, _, _ = self.call(source, ((F(1, 2), F(0), F(1, 2)),), F(1, 2))
        self.assertEqual(result.points[0].face.indices, (0, 2))
        self.assertEqual(result.witness["full_weights"], (F(1, 2), F(0), F(1, 2)))
        self.assertEqual((result.gap, len(result.basis_records)), (F(0), 0))
        wide = F(1, (1 << 511) + 1)
        result, _, _ = self.call(self.source(),
            ((F(1, 2), F(1, 2)), (F(3, 4), F(1, 4))), wide)
        self.assertEqual((result.lower, result.upper, result.gap),
                         (F(-3, 16), F(-3, 16), F(0)))
        self.assertEqual(result.epsilon, wide)

    def test_single_coordinate_has_no_inverse_radius_or_lp(self):
        result, p, _ = self.call(self.source(1), ((F(1),),), F(1))
        self.assertEqual((result.lower, result.upper, result.gap),
                         (F(-1, 4), F(-1, 4), F(0)))
        self.assertEqual((p.lp_state["status"], result.witness["weights"]), ("SINGLETON", (F(1),)))

    def test_invalid_queries_precede_every_point_call(self):
        for values, code in (((0.5, F(1, 2)), "BUNDLE_FRACTION"),
                             ((F(1), F(1)), "BUNDLE_WEIGHT_SUM")):
            source, p = self.source(), Progress()
            with self.assertRaisesRegex(ValueError, code):
                self.call(source, (values,), progress=p)
            self.assertEqual((p.point_attempts, p.point_returns, p.points), (0, 0, []))
            self.assertIsNotNone(p.primary)

    def test_complete_tv_models_keep_all_rows_and_paired_gradients(self):
        source = self.source(tv=True)
        result, _, _ = self.call(source, ((F(1), F(0)), (F(0), F(1))))
        self.assertEqual(tuple(x.row_selections[0].prepared_law.numerators for x in result.points),
                         ((2, 6), (6, 2)))
        for point, cut in zip(result.points, result.cuts):
            self.assertIs(cut.point, point)
            self.assertIs(point.point.source, point.model)
            self.assertIs(point.model.fees, source.fees)
            self.assertEqual(point.model.nodes[2].children, (0, 1))
        self.assertEqual(result.points[0].uncertainty_spec, result.points[1].uncertainty_spec)

    def test_partial_enumeration_and_late_point_preserve_safe_fallback(self):
        source, p = self.source(), Progress()
        class Budget(Work):
            def take(self, kind, units=1):
                if kind == "vertex_bundle.basis" and len(p.basis_records) == 2:
                    self.limit = self.units
                return super().take(kind, units)
        with self.assertRaises(BudgetStop):
            self.call(source, ((F(0), F(1)), (F(1), F(0))), work=self.work(Budget), progress=p)
        self.assertEqual((len(p.points), p.scalar_upper, p.lower_units),
                         (2, F(0), -(1 << 254)))
        self.assertIsNone(p.completed_lp_upper)
        self.assertEqual(p.lp_state["completed_bases"], 1)
        late, error = Progress(), RuntimeError("after point returned")
        class Late(Work):
            def check(self):
                super().check()
                if late.point_records and late.point_records[-1]["local_returned"]:
                    raise error
        with self.assertRaisesRegex(RuntimeError, "after point returned"):
            self.call(source, ((F(1, 2), F(1, 2)),), work=self.work(Late), progress=late)
        self.assertIs(late.primary, error)
        self.assertEqual((late.point_returns, len(late.points)), (1, 0))
        self.assertTrue(late.point_records[0]["progress"].returned)
        self.assertIsNotNone(late.point_records[0]["result"])

    def test_final_check_retains_provisional_and_reuse_cannot_call_again(self):
        source, p, error = self.source(), Progress(), RuntimeError("after bundle result")
        class Late(Work):
            def check(self):
                super().check()
                if p.provisional is not None:
                    raise error
        work = self.work(Late)
        with self.assertRaisesRegex(RuntimeError, "after bundle result"):
            self.call(source, ((F(0), F(1)), (F(1), F(0))), work=work, progress=p)
        self.assertIs(p.primary, error)
        self.assertEqual((p.provisional.upper, p.provisional.gap), (F(-1, 8), F(1, 8)))
        self.assertFalse(p.returned)
        with self.assertRaisesRegex(TypeError, "FRESH_BUNDLE_PROGRESS_REQUIRED"):
            self.call(source, ((F(1, 2), F(1, 2)),), work=work, progress=p)
        self.assertEqual((p.point_attempts, p.point_returns), (2, 2))


if __name__ == "__main__":
    unittest.main()
