"""Population admission tests; actual cohorts run in cloud qualification."""

import copy
import unittest

from .proper_fitting_plan_v4 import ANCESTORS, ARMS, all_runs, identity
from .proper_fitting_study_v4 import INITIAL_OWNER_ARM, plan, scalar_metrics, validate_rows


class CompleteConditionalStudyTests(unittest.TestCase):
    def test_all_twenty_endpoints_and_four_unique_initials_have_the_declared_population(self):
        endpoints, initials = [], []
        for ancestor, arm in all_runs():
            endpoints.append(plan(ancestor, arm))
            if arm == INITIAL_OWNER_ARM:
                initials.append(plan(ancestor, arm, initial=True))
        self.assertEqual(len(endpoints), 20)
        self.assertEqual({row["ancestor"] for row in initials}, {name for name, _ in ANCESTORS})
        self.assertEqual(len(initials), 4)
        self.assertEqual(sum(row["expected_latent_paths"] for row in endpoints + initials), 184320)
        self.assertEqual(sum(row["expected_media_files"] for row in endpoints + initials), 92160)
        self.assertEqual({identity(row["cases"]) for row in endpoints + initials}, {identity(endpoints[0]["cases"])})
        formal_keys = {(row["namespace"], row["source_id"], row["subset"]) for row in endpoints[0]["cases"]}
        qualification = plan(ANCESTORS[0][0], ARMS[-1], qualification=True)
        qualification_keys = {(row["namespace"], row["source_id"], row["subset"]) for row in qualification["cases"]}
        self.assertEqual(len(qualification_keys), 15)
        self.assertFalse(formal_keys & qualification_keys)
        for kwargs in ({"initial": True, "qualification": True}, {"initial": 1}, {"qualification": 1}):
            with self.assertRaises(ValueError):
                plan(ANCESTORS[0][0], INITIAL_OWNER_ARM, **kwargs)
        with self.assertRaises(ValueError):
            plan(ANCESTORS[0][0], ARMS[-1], initial=True)

    def test_missing_duplicated_foreign_and_partial_output_rows_are_rejected(self):
        expected = plan(ANCESTORS[0][0], ARMS[-1], qualification=True)
        rows = [{"case": case, "case_id": identity(case), "actual_latent_particle_paths": 32,
                 "actual_bundles": 4, "actual_generation_media_files": 16} for case in expected["cases"]]
        self.assertEqual(validate_rows(rows, expected)["actual_media_files"], 240)
        corrupted = [rows[:-1], rows + [rows[-1]], list(reversed(rows))]
        duplicate = copy.deepcopy(rows); duplicate[1] = copy.deepcopy(duplicate[0]); corrupted.append(duplicate)
        foreign = copy.deepcopy(rows); foreign[0]["case"]["namespace"] += "/foreign"
        foreign[0]["case_id"] = identity(foreign[0]["case"]); corrupted.append(foreign)
        for key, value in (("actual_latent_particle_paths", 31), ("actual_bundles", 3), ("actual_generation_media_files", 15)):
            partial = copy.deepcopy(rows); partial[0][key] = value; corrupted.append(partial)
        for bad in corrupted:
            with self.assertRaises(ValueError):
                validate_rows(bad, expected)

    def test_negative_unbiased_calibration_and_undefined_public_coordinate_cells_are_retained(self):
        result = {"joint_kernel_U_statistic_K4": -.1,
            "normalized_joint_log_mean_emission": {"1": -4., "4": -5., "16": -3., "32": -3.5},
            "text": {name: {"unbiased_Brier": {"unbiased_pair_squared_error": -.01},
                "known_law_calibration": ({"unbiased_pair_squared_error": -.02} if name == "shape" else None),
                "outside_four_task_classes_mass": .1, "finite_particle_log_score_by_K": {"1": -2., "4": -3.}}
                for name in ("shape", "tone")},
            "deliveries": [{"media_MSE": {name: .25 for name in ("image", "audio", "video")},
                "known_coordinate_diagnostics": {name: {"public_known_coordinates": (2 if name == "image" else 0),
                    "known_integer_mismatches": (index % 2 if name == "image" else 0)} for name in ("image", "audio", "video")},
                "text_correct": [index % 2 == 0, True]} for index in range(4)]}
        metrics = scalar_metrics(result)
        self.assertEqual(metrics["shape_known_law_L2_U"], -.02)
        self.assertIsNone(metrics["tone_known_law_L2_U"])
        self.assertEqual(metrics["image_known_integer_mismatch_rate"], .25)
        self.assertIsNone(metrics["audio_known_integer_mismatch_rate"])
        self.assertEqual(metrics["shape_actual_accuracy"], .5)
        self.assertEqual(metrics["joint_log_mean_K4"], -5.)
        incomplete = copy.deepcopy(result); incomplete["deliveries"].pop()
        with self.assertRaises(ValueError):
            scalar_metrics(incomplete)
        nonfinite = copy.deepcopy(result); nonfinite["joint_kernel_U_statistic_K4"] = float("nan")
        with self.assertRaises(ArithmeticError):
            scalar_metrics(nonfinite)


if __name__ == "__main__":
    unittest.main()
