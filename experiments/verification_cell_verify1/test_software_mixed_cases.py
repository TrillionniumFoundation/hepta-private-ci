import unittest

from .software_literals import normalize
from .software_mixed_cases import mixed_cases
from .software_tasks import execute


class MixedPopulationTests(unittest.TestCase):
    def test_renaming_preserves_real_outcomes_and_pairs_do_not_reveal_target_order(self):
        original = mixed_cases(977003, 1, 256, "development-shape")
        renamed = mixed_cases(977003, 1, 256, "development-shape", renamed=True)
        self.assertEqual(len(original), 18)
        checked = set()
        for before, after in zip(original, renamed):
            self.assertEqual(before["composition"], after["composition"])
            self.assertEqual(len({case["task_id"] for case in after["cases"]}), 2)
            for left, right in zip(before["cases"], after["cases"]):
                if left["task_id"] in checked:
                    continue
                checked.add(left["task_id"])
                self.assertEqual(execute(left)["observed"], execute(right)["observed"])
                self.assertNotEqual(normalize(left["public"])["normalized_public_sha256"],
                                    normalize(right["public"])["normalized_public_sha256"])
        self.assertEqual(len(checked), 24)


if __name__ == "__main__":
    unittest.main()
