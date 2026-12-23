"""Exercise saved-fit verification without opening an archive or running a model."""
import csv
import io
import math
import unittest

import numpy as np

from feedback_parent import _saved_metrics


class SavedMetricOffsetTests(unittest.TestCase):
    def verify_uniform_head(self, shift):
        parameters = np.zeros(166, dtype=np.float64)
        parameters[156:] = shift
        labels = np.zeros(5999, dtype=np.uint8)
        table = io.StringIO()
        writer = csv.writer(table)
        writer.writerow(
            ["sample", "label"] + [f"f{i}" for i in range(8)] + [f"l{i}" for i in range(10)]
        )
        for position in range(256):
            sample = (37 * position + 17) % 1000
            writer.writerow([sample, 0] + [0.0] * 8 + [shift] * 10)
        reported = {
            "operation": "features",
            "dataset": "fit_panel",
            "examples": 256,
            "mean_ce": math.log(10.0),
            "correct": 256,
            "accuracy": 1.0,
        }
        validation = {
            "head_logits_scaled_tolerance": 1e-12,
            "saved_ce_absolute_tolerance": 1e-12,
        }
        actual = _saved_metrics(
            table.getvalue().encode("utf-8"), labels, parameters, reported, validation
        )
        self.assertLessEqual(abs(actual["mean_ce"] - math.log(10.0)), 1e-12)
        self.assertEqual(actual["correct"], 256)
        self.assertEqual(actual["maximum_head_logit_absolute_error"], 0.0)

    def test_ordinary_uniform_saved_metric_is_preserved(self):
        self.verify_uniform_head(0.0)

    def test_saved_metric_is_invariant_to_finite_common_offsets(self):
        for shift in [2.0**30, 2.0**54, 2.0**55, -(2.0**55)]:
            with self.subTest(shift=shift):
                self.verify_uniform_head(shift)


if __name__ == "__main__":
    unittest.main()
