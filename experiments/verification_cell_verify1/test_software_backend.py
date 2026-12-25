import unittest

from .software_backend import software_messages
from .software_tasks import cases


class SoftwareBoundaryTests(unittest.TestCase):
    def test_messages_cannot_include_labels_fault_names_or_hidden_tests(self):
        case = cases("train", groups=1)[0]
        message = software_messages(case["public"], "neutral")
        self.assertIn(case["public"]["specification"], message[0]["content"])
        for key in ("target", "fault", "hidden_tests", "split", "task_id", "source_group"):
            with self.assertRaises(ValueError):
                software_messages({**case["public"], key: "injected"}, "neutral")


if __name__ == "__main__":
    unittest.main()
