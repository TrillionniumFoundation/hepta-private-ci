import math
import unittest

import numpy as np

from .model_heads import head_score
from .software_pair_rank import fit, objective_rows, rank_score


class RelativeObjectiveTests(unittest.TestCase):
    def fixture(self):
        rows = []
        for group in range(2):
            for target in (0.0, 1.0):
                vector = [float(group), target]+[0.0]*1022
                rows.append(dict(task_id=str(len(rows)), split="train", source_group=f"train/unit/{group}",
                    features=vector, target=[target]))
        head = dict(feature_count=1024, mean=[0.0]*1024, scale=[1.0]*1024)
        return rows, dict(heads=[head, head], base_sha256="unit-only")

    def test_matching_removes_shared_task_coordinate_and_all_actual_steps_descend(self):
        rows, bundle = self.fixture()
        x, _, records = objective_rows(rows, bundle["heads"][0], "rank_matched")
        self.assertEqual(len(records), 2)
        np.testing.assert_array_equal(x[:, 0], [0.0, 0.0])
        cross, _, _ = objective_rows(rows, bundle["heads"][0], "rank_cross_group")
        self.assertTrue(np.any(cross[:, 0] != 0))
        for objective in ("absolute_curvature", "rank_matched", "rank_cross_group"):
            heads, receipt = fit(rows, bundle, objective)
            self.assertTrue(receipt["all_gradient_steps_monotone"])
            for head in heads:
                self.assertGreater(head_score(head, rows[1]["features"], "unit-only"),
                                   head_score(head, rows[0]["features"], "unit-only"))
            if objective == "rank_matched":
                left, right = rows[0]["features"], rows[1]["features"]
                offset = [10.0]*1024
                delta = rank_score(heads, right)-rank_score(heads, left)
                moved = rank_score(heads, [a+b for a, b in zip(right, offset)])-rank_score(heads, [a+b for a, b in zip(left, offset)])
                self.assertAlmostEqual(delta, moved, places=12)

    def test_two_sigmoid_aggregation_can_shift_but_one_linear_order_cannot(self):
        sigmoid = lambda x: 1/(1+math.exp(-x))
        left, right = [1.0, 0.0], [0.0, 2.0]
        vote = lambda row: sum(sigmoid(value) for value in row)/2
        self.assertLess(vote(left), vote(right))
        moved_left, moved_right = [left[0], left[1]-10], [right[0], right[1]-10]
        self.assertGreater(vote(moved_left), vote(moved_right))
        self.assertLess(sum(left), sum(right))
        self.assertLess(sum(moved_left), sum(moved_right))


if __name__ == "__main__":
    unittest.main()
