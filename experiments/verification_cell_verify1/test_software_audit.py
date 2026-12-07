import copy
import unittest

from .model_protocol import digest
from .software_audit import check_record
from .software_tasks import cases, execute


class SourceLinkageTests(unittest.TestCase):
    def setUp(self):
        self.case = cases("train", 1)[0]
        outcome = execute(self.case)
        context = {"case_id": self.case["task_id"], "split": "train", "source_group": self.case["source_group"]}
        self.row = dict(task_id=self.case["task_id"], split="train", source_group=self.case["source_group"],
                        context=self.case["public"]["context"],
                        features=[1.0, 2.0], target=[float(outcome["goal_error"])], evidence_sha256=digest(self.case["public"]),
                        feature_operation_id="unit-feature", outcome_operation_id="real-unit-outcome")
        self.operations = {"unit-feature": dict(kind="model_features", status="completed", context=context,
                           view=self.case["public"], evidence_sha256=self.row["evidence_sha256"], feature_sha256=digest([1.0, 2.0]), feature_dimension=2),
                           "real-unit-outcome": dict(kind="independent_software_execution", status="completed", context=context, outcome=outcome)}

    def test_vector_label_and_case_cannot_be_swapped_after_their_operations(self):
        self.assertTrue(check_record(self.row, self.operations, self.case))
        for field, replacement in (("features", [2.0, 1.0]), ("target", [1.0-self.row["target"][0]]),
                                    ("source_group", "other"), ("feature_operation_id", "absent")):
            changed = {**self.row, field: replacement}
            self.assertFalse(check_record(changed, self.operations, self.case))

    def test_claimed_success_cannot_override_observed_wrong_outputs(self):
        operations = copy.deepcopy(self.operations)
        operations["real-unit-outcome"]["outcome"]["observed"] = []
        operations["real-unit-outcome"]["outcome"]["goal_error"] = False
        self.assertFalse(check_record({**self.row, "target": [0.0]}, operations, self.case))


if __name__ == "__main__":
    unittest.main()
