"""Selection checks that never execute a training or qualification run."""

from pathlib import Path
import unittest
from unittest.mock import patch

import run_joint_multistart as multistart


class TrainingLossOnly(dict):
    def __getitem__(self, key):
        if key != "final_train_loss":
            raise AssertionError("Selection accessed a non-training field: " + key)
        return super().__getitem__(key)


class MultistartSelectionTests(unittest.TestCase):
    def test_invalid_mode_and_unpinned_qualification_stop_before_source_access(self):
        with patch.object(multistart, "source_identity",
                          side_effect=AssertionError("Guard reached source or execution stage")):
            with self.assertRaisesRegex(ValueError, "Mode"):
                multistart.run(Path("must_not_be_created"), "developmnt")
            with self.assertRaisesRegex(ValueError, "source commit"):
                multistart.run(Path("must_not_be_created"), "qualification")

    def test_conflicting_heldout_and_pass_fields_cannot_select_the_trial(self):
        trials = [TrainingLossOnly(final_train_loss=.04, final_heldout_loss=1e-15,
                                   passed=True, teacher_parameter_error=0.),
                  TrainingLossOnly(final_train_loss=.001, final_heldout_loss=100.,
                                   passed=False, teacher_parameter_error=100.)]
        self.assertEqual(multistart.selected_trial(trials), 1)
        trials[0]["final_heldout_loss"], trials[1]["final_heldout_loss"] = 1e100, 1e-100
        trials[0]["passed"], trials[1]["passed"] = False, True
        self.assertEqual(multistart.selected_trial(trials), 1)

    def test_nonfinite_training_losses_are_excluded_and_ties_are_stable(self):
        failures = [{}, {"final_train_loss": float("nan")},
                    {"final_train_loss": float("inf")},
                    {"final_train_loss": -float("inf")}]
        self.assertIsNone(multistart.selected_trial(failures))
        self.assertIsNone(multistart.selected_trial([]))
        trials = failures + [{"final_train_loss": .02}, {"final_train_loss": .02}]
        self.assertEqual(multistart.selected_trial(trials), len(failures))


if __name__ == "__main__":
    unittest.main(verbosity=2)
