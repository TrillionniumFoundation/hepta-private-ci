"""Reported paired contracts reject absent and mismatched training controls."""
import copy
import json
import tempfile
import unittest
from pathlib import Path

import test_compact_stem_pair_review as fixture


class TrainingControlTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.rows = fixture.dataset()
        self.m = fixture.arm(self.temp.name, "mmbert-small", "a" * 40, self.rows)
        self.g = fixture.arm(self.temp.name, "granite-97m-multilingual-r2", "b" * 40, self.rows)
        self.originals = [json.loads(Path(arm["manifest"]).read_text())
                          for arm in (self.m, self.g)]

    def review(self):
        return fixture.PairReviewTests.review(self)

    def write_both(self, change):
        for arm, original in zip((self.m, self.g), self.originals):
            value = copy.deepcopy(original)
            change(value)
            fixture.write(arm["manifest"], value)

    def test_equal_missing_and_invalid_controls_are_rejected(self):
        for key in ("shots", "steps", "batch_size", "seed", "head_kind", "device",
                    "threads", "max_tokens_per_model", "task_id", "optimizer"):
            for missing in (True, False):
                with self.subTest(key=key, missing=missing):
                    def change(value):
                        if missing:
                            value.pop(key)
                        else:
                            value[key] = None
                    self.write_both(change)
                    with self.assertRaises(ValueError):
                        self.review()
        for key, invalid in (("shots", 0), ("steps", True), ("batch_size", -1),
                             ("seed", False), ("head_kind", "unknown"), ("threads", 0),
                             ("max_tokens_per_model", 513), ("device", "  "),
                             ("task_id", "another-task")):
            with self.subTest(key=key, value=invalid):
                self.write_both(lambda value: value.update({key: invalid}))
                with self.assertRaises(ValueError):
                    self.review()

    def test_different_learning_rates_and_invalid_optimizer_are_rejected(self):
        granite = copy.deepcopy(self.originals[1])
        granite["optimizer"]["lr"] = 1.0
        fixture.write(self.g["manifest"], granite)
        with self.assertRaisesRegex(ValueError, "matched-training drift: optimizer"):
            self.review()
        for key, invalid in (("lr", 0), ("lr", True), ("betas", [1.0, .999]),
                             ("eps", -1), ("weight_decay", -1), ("amsgrad", 1),
                             ("implementation", "unknown")):
            with self.subTest(key=key, value=invalid):
                self.write_both(lambda value: value["optimizer"].update({key: invalid}))
                with self.assertRaises(ValueError):
                    self.review()

    def test_selected_training_cases_are_rederived_from_the_declared_inputs(self):
        self.write_both(lambda value: value.update({"selected_train_case_digest": "d" * 64}))
        with self.assertRaisesRegex(ValueError, "selected training cohort"):
            self.review()


if __name__ == "__main__":
    unittest.main()
