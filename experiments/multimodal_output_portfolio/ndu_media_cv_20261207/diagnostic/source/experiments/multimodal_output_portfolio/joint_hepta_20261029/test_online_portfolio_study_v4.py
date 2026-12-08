"""Full population and stream pairing without any DEV outcome access."""

from dataclasses import replace
import unittest

from .online_portfolio_policy_v4 import ARMS
from .online_portfolio_study_v4 import OnlinePlanV4, validate_online_rows


class OnlinePlanTests(unittest.TestCase):
    def test_complete_interleaved_plan_and_blocks_have_exact_same_population(self):
        plan = OnlinePlanV4()
        cases = list(plan.cases())
        self.assertEqual(len(cases), 10240)
        self.assertEqual(len({case.case_id for case in cases}), len(cases))
        combined = []
        for index in range(8):
            block, current = plan.block(index)
            self.assertEqual(block["planned_requests"], 1280)
            combined.extend(current)
        self.assertEqual(combined, cases)
        for start in range(0, len(cases), 20):
            group = cases[start:start + 20]
            self.assertEqual(len({(case.source_id, case.prefix_draw, case.future_draw) for case in group}), 1)
            self.assertEqual(len({(case.ancestor, case.arm) for case in group}), 20)

    def test_raw_prefix_future_seeds_are_independent_of_the_selected_arm(self):
        case = next(iter(OnlinePlanV4().cases()))
        for arm in ARMS:
            self.assertEqual(replace(case, arm=arm).seeds, case.seeds)
        changed = replace(case, future_draw=case.future_draw + 1)
        self.assertEqual(changed.seeds.policy_seed, case.seeds.policy_seed)
        self.assertEqual(changed.seeds.prefix_core_seed, case.seeds.prefix_core_seed)
        self.assertNotEqual(changed.seeds.continuation_core_seed, case.seeds.continuation_core_seed)
        self.assertNotEqual(changed.seeds.emission_seed, case.seeds.emission_seed)
        qualification = replace(case, integration=True)
        self.assertNotEqual(qualification.seeds, case.seeds)
        self.assertNotEqual(qualification.source_namespace, case.source_namespace)

    def test_failed_cells_still_required_and_qualification_never_consumes_DEV(self):
        plan = OnlinePlanV4(integration=True)
        cases = list(plan.cases())
        self.assertEqual(len(cases), 160)
        self.assertTrue(all(case.data_role == "QUALIFICATION" for case in cases))
        rows = [{"case_id": case.case_id, "case": case.declaration(), "failure": "retained"} for case in cases]
        validate_online_rows(rows, cases)
        for bad in (rows[:-1], rows + [rows[0]], list(reversed(rows))):
            with self.assertRaises(ValueError):
                validate_online_rows(bad, cases)


if __name__ == "__main__":
    unittest.main()
