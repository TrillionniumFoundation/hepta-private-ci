"""Small mechanism checks; never downloads or reads new official tra samples."""

import ast
import tempfile
import unittest
from pathlib import Path

import numpy as np

from confirmation import (SOURCE, actual_evaluation, align_official_test, corrupt_inputs,
                          duplicate_report, exact_evaluation, load_protocol,
                          paired_bootstrap, parse_official_csv, save_npz)


def synthetic_generator():
    shapes = {"encoder.0": (32, 128), "encoder.2": (16, 32),
              "text_head": (10, 16), "image_head": (64, 16),
              "text_refiner.0": (32, 90), "text_refiner.2": (10, 32),
              "image_refiner.0": (32, 90), "image_refiner.2": (64, 32)}
    weights = {}
    for name, shape in shapes.items():
        weights[name + ".weight"] = np.zeros(shape, dtype=np.float32)
        weights[name + ".bias"] = np.zeros(shape[0], dtype=np.float32)
    policy = dict(width=100, margin=0.0)
    for name, outputs in (("root", 2), ("after_t", 1), ("after_i", 1)):
        policy[name] = dict(weight=np.zeros((10, 100, outputs)), bias=-np.ones((10, outputs)))
    return weights, policy


class ConfirmationTests(unittest.TestCase):
    def test_frozen_protocol_and_no_training_entrypoint(self):
        protocol = load_protocol()
        self.assertEqual(protocol["official_metadata_claim"]["optdigits.tra_rows"], 3823)
        self.assertEqual(protocol["corruption"]["master_seed"], 2026122303)
        trees = [ast.parse((SOURCE / name).read_text())
                 for name in ("confirmation.py", "confirmation_data.py")]
        calls = {node.func.id for tree in trees for node in ast.walk(tree)
                 if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)}
        self.assertFalse(calls.intersection({"fit_candidates", "fit_head", "regression_design", "train_and_select"}))

    def test_official_parser_rejects_noninteger_or_wrong_layout(self):
        row = [0] * 64 + [3]
        payload = (",".join(map(str, row)) + "\n").encode()
        counts = [0] * 10
        counts[3] = 1
        pixels, labels = parse_official_csv(payload, 1, counts)
        self.assertEqual(pixels.shape, (1, 64))
        self.assertEqual(labels.tolist(), [3])
        with self.assertRaises(ValueError):
            parse_official_csv(payload.replace(b"0,", b"0.5,", 1), 1, counts)
        with self.assertRaises(ValueError):
            parse_official_csv(payload, 2, counts)

    def test_exact_original_id_alignment_rejects_permutation(self):
        pixels = np.zeros((6, 64), dtype=np.uint8)
        pixels[:, 0] = np.arange(6)
        labels = np.arange(6, dtype=np.int64)
        with tempfile.TemporaryDirectory() as temporary:
            bundle = Path(temporary)
            for name, ids in (("train", np.array([4, 0])), ("validation", np.array([5, 1])),
                              ("test", np.array([2, 3]))):
                target_name = "train.npz" if name == "train" else f"{name}_targets.npz"
                save_npz(bundle / "data" / target_name,
                         dict(id=ids, target=(pixels[ids] / 16).astype(np.float32), label=labels[ids]))
                if name != "train":
                    save_npz(bundle / "data" / f"{name}_inputs.npz", dict(id=ids, x=np.zeros((2, 128))))
            receipt = align_official_test(pixels, labels, bundle)
            self.assertEqual(receipt["matched_rows"], 6)
            with self.assertRaises(ValueError):
                align_official_test(pixels[[1, 0, 2, 3, 4, 5]], labels, bundle)
            with self.assertRaises(ValueError):
                align_official_test(pixels, labels[::-1], bundle)

    def test_duplicates_are_described_without_exclusion(self):
        pixels = np.zeros((4, 64), dtype=np.uint8)
        pixels[2, 0] = 1
        pixels[3, 0] = 2
        labels = np.array([0, 1, 2, 3])
        report = duplicate_report(pixels, labels, pixels[[0, 3]], labels[[0, 3]])
        self.assertEqual(report["tra_repeated_rows_beyond_first"], 1)
        self.assertTrue(report["tra_groups"][0]["conflicting_labels"])
        self.assertEqual(report["tra_rows_matching_any_tes"], 3)
        self.assertEqual(len(pixels), 4)

    def test_corruption_is_fixed_and_label_blind(self):
        pixels = np.tile(np.arange(64) % 17, (8, 1)).astype(np.uint8)
        a = corrupt_inputs(pixels, np.zeros(8, dtype=np.int64))
        b = corrupt_inputs(pixels, np.ones(8, dtype=np.int64))
        np.testing.assert_array_equal(a["x"], b["x"])
        self.assertEqual(a["x"].dtype, np.float32)
        self.assertTrue(np.isin(a["x"][:, 64:], [0, 1]).all())
        self.assertTrue((a["x"][:, :64][a["x"][:, 64:] == 0] == 0).all())
        self.assertFalse(np.array_equal(a["x"][0], a["x"][1]))

    def test_closed_form_expected_law_and_compact_actual_paths(self):
        weights, policy = synthetic_generator()
        inputs = np.zeros((7, 128), dtype=np.float32)
        targets = np.zeros((7, 64), dtype=np.float32)
        labels = np.zeros(7, dtype=np.int64)
        exact = exact_evaluation(weights, inputs, targets, labels, policy, "TI", batch_size=3)
        # Uniform digit, constant image 0.5: quality=.1*(1-.25)=.075.
        np.testing.assert_allclose(exact["quality"], .075, atol=1e-8)
        np.testing.assert_allclose(exact["macs"][0], 5992, atol=.002)
        np.testing.assert_allclose(exact["macs"][1], 13920, atol=.003)
        actual = actual_evaluation(weights, inputs, targets, labels, policy, "TI", 1103)
        np.testing.assert_array_equal(actual["macs"][0], 5992)
        np.testing.assert_array_equal(actual["macs"][1], 13920)
        np.testing.assert_array_equal(actual["route_code"][0], 0)
        np.testing.assert_array_equal(actual["route_code"][1], 2)
        np.testing.assert_array_equal(actual["trace_length"][0], 1)
        np.testing.assert_array_equal(actual["trace_length"][1], 2)
        np.testing.assert_array_equal(actual["trace_scores_count"][1], 0)
        np.testing.assert_allclose(actual["pixel_error"], .25)
        np.testing.assert_allclose(actual["quality"], .75 * (actual["token"] == 0))
        self.assertEqual(actual["trace_scores"].shape, (2, 7, 2, 2))

    def test_bootstrap_keeps_all_seed_differences_on_same_image(self):
        values = np.arange(17, dtype=np.float64) - 8
        paired = np.stack([values, -values, np.zeros_like(values)])
        means = paired_bootstrap(paired, replicates=257)
        np.testing.assert_array_equal(means, np.zeros(257))


if __name__ == "__main__":
    unittest.main()
