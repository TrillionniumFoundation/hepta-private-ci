"""Synthetic contract checks only: no model, latent path or media execution."""

import copy
import math
import unittest

import numpy as np

from .temporal_fitting_analysis_v1 import (
    METRICS,
    analyze,
    structurally_undefined,
    validate_population,
)
from .temporal_fitting_plan_v1 import (
    BOOTSTRAP_REPLICATES,
    BOOTSTRAP_SEED,
    EVALUATION_HORIZONS,
    SUBSETS,
    TEST_SOURCES,
    evaluation_case,
    identity,
    model_entries,
    protocol,
)


def synthetic_population():
    models = list(model_entries())
    rows = []
    effect = {None: 0.0, "H1-U24": 0.02, "H3-U24": 0.04, "H1-U72": 0.03}
    for model in models:
        for horizon in EVALUATION_HORIZONS:
            for source in range(TEST_SOURCES):
                for subset in SUBSETS:
                    case = evaluation_case(source, subset, horizon)
                    common = source * 0.001 + subset * 0.0001 + horizon * 0.0002
                    delta = effect[model["condition"]]
                    metrics = {}
                    for name in METRICS:
                        value = common + delta
                        if name == "joint_kernel_K4":
                            value = -0.25 + common + delta * (1 + source / TEST_SOURCES)
                        elif "log_mean" in name:
                            value -= 10.0
                        elif name.endswith(("_Brier_U", "_known_law_L2_U")):
                            value -= 0.2
                        metrics[name] = (
                            None if structurally_undefined(name, subset) else value
                        )
                    rows.append(
                        {
                            "model_id": model["model_id"],
                            "case": case,
                            "case_id": identity(case),
                            "directory": "SYNTHETIC_ONLY/"
                            + identity([model["model_id"], case]),
                            "result_sha256": identity(
                                ["synthetic receipt only", model["model_id"], case]
                            ),
                            "metrics": metrics,
                            "actual_latent_particle_paths": 4,
                            "actual_bundles": 4,
                            "actual_generation_media_files": 16,
                            "actual_core_transitions": 4 * horizon,
                            "failure": False,
                        }
                    )
    bindings = {
        "source_manifest_sha256": "1" * 64,
        "qualification_sha256": "2" * 64,
        "registry_sha256": "3" * 64,
        "protocol_sha256": identity(protocol()),
        "row_collection_sha256": identity(rows),
    }
    return rows, models, bindings


class TemporalAnalysisContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.models, cls.bindings = synthetic_population()
        cls.result = analyze(cls.rows, cls.models, bindings=cls.bindings)

    def altered(self, mutate, index=0):
        rows = list(self.rows)
        rows[index] = copy.deepcopy(rows[index])
        mutate(rows[index])
        bindings = {**self.bindings, "row_collection_sha256": identity(rows)}
        return rows, bindings

    def test_complete_population_denominators_and_signed_scores(self):
        r = self.result
        self.assertEqual(r["complete_rows"], 13440)
        self.assertEqual(r["actual_latent_particle_paths"], 53760)
        self.assertEqual(r["actual_generation_media_files"], 215040)
        self.assertEqual(r["actual_core_transitions"], 107520)
        self.assertEqual(
            (len(r["contrasts"]), r["primary_contrasts"], r["secondary_contrasts"]),
            (96, 48, 48),
        )
        self.assertEqual(r["metric_contrast_pairs"], 2016)
        self.assertEqual(
            r["metric_denominators"]["shape_known_law_L2_U"][
                "defined_masks_per_source"
            ],
            9,
        )
        self.assertEqual(
            r["metric_denominators"]["tone_known_law_L2_U"]["defined_masks_per_source"],
            11,
        )
        self.assertEqual(
            r["metric_denominators"]["image_known_integer_mismatch_rate"][
                "defined_masks_per_source"
            ],
            8,
        )
        self.assertLess(
            r["model_horizon_summaries"][0]["metrics"]["joint_kernel_K4"]["mean"], 0
        )
        self.assertLess(
            r["model_horizon_summaries"][0]["metrics"]["shape_Brier_U"]["mean"], 0
        )
        self.assertEqual(r["new_neural_requests_or_optimizer_updates"], 0)

    def test_independent_source_resample_arithmetic(self):
        row = next(
            row
            for row in self.result["contrasts"]
            if row["role"] == "primary"
            and row["evaluation_horizon"] == 1
            and row["left_model_id"].endswith("h3-u24")
            and row["right_model_id"].endswith("h1-u24")
        )
        metric = row["metrics"]["joint_kernel_K4"]
        expected = [0.02 * (1 + source / 16) for source in range(16)]
        self.assertAlmostEqual(
            metric["mean_difference"], math.fsum(expected) / 16, places=14
        )
        rng = np.random.Generator(np.random.PCG64(BOOTSTRAP_SEED))
        indices = rng.integers(0, 16, size=(BOOTSTRAP_REPLICATES, 16), dtype=np.int64)
        independent = [
            math.fsum(expected[int(i)] for i in sample) / 16 for sample in indices
        ]
        bounds = np.quantile(independent, [0.025, 0.975], method="linear")
        for actual, correct in zip(
            metric["nominal_percentile_95"], bounds, strict=True
        ):
            self.assertAlmostEqual(actual, correct, places=14)
        self.assertEqual(
            self.result["bootstrap"]["indices_sha256"], identity(indices.tolist())
        )

    def test_missing_and_duplicate_cells_are_rejected(self):
        rows = self.rows[:-1]
        with self.assertRaises(ValueError):
            validate_population(
                rows,
                self.models,
                bindings={**self.bindings, "row_collection_sha256": identity(rows)},
            )
        rows = list(self.rows)
        rows[1] = rows[0]
        with self.assertRaises(ValueError):
            validate_population(
                rows,
                self.models,
                bindings={**self.bindings, "row_collection_sha256": identity(rows)},
            )

    def test_case_seed_namespace_and_actual_count_changes_are_rejected(self):
        changes = (
            lambda row: row["case"]["core_seeds"].__setitem__(0, 1),
            lambda row: row["case"].__setitem__("namespace", "old/DEV"),
            lambda row: row.__setitem__("actual_generation_media_files", 15),
            lambda row: row.__setitem__("actual_core_transitions", 3),
            lambda row: row.__setitem__("failure", True),
        )
        for mutate in changes:
            rows, bindings = self.altered(mutate)
            with self.assertRaises(ValueError):
                validate_population(rows, self.models, bindings=bindings)

    def test_structural_none_and_numeric_domains_are_enforced(self):
        # First mask is image-only: shape oracle absent, tone oracle defined.
        changes = (
            lambda row: row["metrics"].__setitem__("shape_known_law_L2_U", 0.0),
            lambda row: row["metrics"].__setitem__("tone_known_law_L2_U", None),
            lambda row: row["metrics"].__setitem__(
                "audio_known_integer_mismatch_rate", 0.0
            ),
            lambda row: row["metrics"].__setitem__("image_MSE", -0.1),
            lambda row: row["metrics"].__setitem__("shape_actual_accuracy", 1.1),
            lambda row: row["metrics"].__setitem__("joint_kernel_K4", True),
        )
        for mutate in changes:
            rows, bindings = self.altered(mutate)
            with self.assertRaises(ValueError):
                validate_population(rows, self.models, bindings=bindings)

    def test_binding_and_completed_model_population_are_enforced(self):
        for name in ("row_collection_sha256", "protocol_sha256"):
            with self.assertRaises(ValueError):
                validate_population(
                    self.rows, self.models, bindings={**self.bindings, name: "0" * 64}
                )
        models = copy.deepcopy(self.models)
        models[-1]["completed_updates"] -= 1
        with self.assertRaises(ValueError):
            validate_population(self.rows, models, bindings=self.bindings)
        with self.assertRaises(ValueError):
            validate_population(self.rows, self.models[:-1], bindings=self.bindings)


if __name__ == "__main__":
    unittest.main()
