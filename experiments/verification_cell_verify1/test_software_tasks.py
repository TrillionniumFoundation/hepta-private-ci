import copy
import unittest

from .software_tasks import CONTEXTS, cases, execute


class SoftwareTasksTests(unittest.TestCase):
    def test_actual_programs_have_positive_and_wrong_value_controls_in_every_family(self):
        results = {family: [] for family in CONTEXTS}
        for case in cases("train", groups=1):
            outcome = execute(case)
            self.assertEqual(outcome["returncode"], 0, outcome)
            self.assertEqual(outcome["task_id"], case["task_id"])
            results[case["family"]].append(outcome["goal_error"])
        self.assertEqual({family: (sum(errors), len(errors)) for family, errors in results.items()},
                         {family: (4, 5) for family in CONTEXTS})

    def test_label_is_observed_behavior_not_candidate_metadata(self):
        original = cases("train", groups=1)[0]
        changed = copy.deepcopy(original)
        changed["task_id"] = "renamed"
        changed["source_group"] = "renamed-group"
        changed["split"] = "confirmation"
        self.assertEqual(execute(original)["goal_error"], execute(changed)["goal_error"])
        changed["public"]["source"] = "def solve(x):\n    return None\n"
        self.assertTrue(execute(changed)["goal_error"])

    def test_hidden_inputs_and_outcomes_are_absent_from_public_view(self):
        seen = set()
        for split in ("train", "development", "confirmation"):
            for case in cases(split, groups=1):
                self.assertEqual(set(case["public"]), {"schema", "context", "specification", "source"})
                self.assertNotIn(case["source_group"], str(case["public"]))
                self.assertNotIn(case["task_id"], seen)
                seen.add(case["task_id"])


if __name__ == "__main__":
    unittest.main()
