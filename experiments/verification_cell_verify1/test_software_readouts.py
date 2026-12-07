import json
import unittest

from .model_protocol import digest
from .software_readouts import binary_metrics, calibrate, fit_calibration, fit_readouts, readout_predictions


class SoftwareReadoutsTests(unittest.TestCase):
    def rows(self):
        return [dict(task_id=str(index), split="train", source_group=str(index//4),
                     features=[float(index%2), float(index%3)], target=[float(index%2)])
                for index in range(24)]

    def test_true_readout_fit_cold_parameters_and_source_partition(self):
        rows = self.rows()
        heads = fit_readouts(rows, "a"*64)
        predictions = [sum(readout_predictions(heads, row, "a"*64))/3 for row in rows]
        self.assertLess(binary_metrics(predictions, [row["target"][0] for row in rows])["brier"], 0.05)
        restored = json.loads(json.dumps(heads))
        self.assertEqual(predictions, [sum(readout_predictions(restored, row, "a"*64))/3 for row in rows])
        self.assertEqual(heads[0]["training_data_sha256"], digest(rows))
        rows[0]["split"] = "confirmation"
        with self.assertRaises(ValueError):
            fit_readouts(rows, "a"*64)

    def test_calibration_fits_observations_and_preserves_ranking(self):
        scores, targets = [0.02, 0.03, 0.07, 0.08], [0, 0, 1, 1]
        fitted = fit_calibration(scores, targets, ["g1", "g1", "g2", "g2"])
        values = [calibrate(fitted, score) for score in scores]
        self.assertEqual(values, sorted(values))
        self.assertLess(binary_metrics(values, targets)["log_loss"], binary_metrics(scores, targets)["log_loss"])
        fitted["bias"] += 0.1
        with self.assertRaises(ValueError):
            calibrate(fitted, 0.2)


if __name__ == "__main__":
    unittest.main()
