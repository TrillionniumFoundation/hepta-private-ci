"""Whole-episode controls, retained populations and matched conditional draws."""

from dataclasses import asdict
import unittest

from .budget_v3 import ServiceBudget
from .sampled_branch_dataset_v3 import BranchPlan
from .sampled_branch_study_v3 import StudyPlan, static_schedules


class BranchStudyTests(unittest.TestCase):
    def test_conditional_population_keeps_original_predeclared_streams(self):
        old = {(c.ancestor, c.source_id, c.prefix_draw, c.future_draw, c.suffix): c
               for c in BranchPlan().cases("TRAIN")}
        current = list(StudyPlan().training_branches())
        for case in current:
            before = old[(case.ancestor, case.source_id, case.prefix_draw, case.future_draw, case.actions[1:])]
            self.assertEqual(asdict(case.seeds), asdict(before.seeds))
            self.assertEqual(case.source_namespace, before.source_namespace)
        self.assertEqual(len(current), len(old))

    def test_all_static_sequences_admit_complete_delivery_without_truncation(self):
        candidates = static_schedules()
        self.assertIn(("stop",), candidates)
        self.assertIn(("image", "audio", "stop"), candidates)
        self.assertNotIn(("shared", "shared", "stop"), candidates)
        self.assertNotIn(("verify", "verify", "stop"), candidates)
        for sequence in candidates:
            budget = ServiceBudget(140).charge("encode")
            for action in sequence:
                self.assertTrue(budget.affordable(action))
                budget = budget.charge(action)
            self.assertEqual(budget.charge("delivery").phase, "delivered")

    def test_global_controls_share_CAL_draws_but_have_distinct_actual_requests(self):
        plan = StudyPlan()
        selected = {label: 2 for label, _ in plan.ancestors}
        cases = list(plan.calibration(selected))
        keys = {c.case_id for c in cases}
        self.assertEqual(len(keys), len(cases))
        block = [c for c in cases if c.ancestor == cases[0].ancestor
                 and c.source_id == 0 and c.prefix_draw == 0 and c.future_draw == 0]
        self.assertEqual(len(block), 7)
        self.assertEqual(len({tuple(asdict(c.seeds).items()) for c in block}), 1)
        self.assertEqual({c.actions for c in block if not c.conditional}, {("stop",), ("image", "stop")})
        self.assertEqual(plan.declaration()["total_episodes"], 38400)
        self.assertEqual(len(list(plan.static_selection())), 20992)


if __name__ == "__main__":
    unittest.main()
