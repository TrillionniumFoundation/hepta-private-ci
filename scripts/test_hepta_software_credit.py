"""Missing-target, independent-solver and actual cold-process boundaries."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np

from experiments.verification_cell_verify1.masked_credit import ObservedActionRidge
from experiments.verification_cell_verify1.model_protocol import canonical, digest
from scripts.hepta_cells.software_credit_fit import (
    next_use,
    ordinary_svd,
    predict,
    save_bound_checkpoint,
)
from scripts.hepta_cells.software_credit_sources import (
    observations_for,
    operation_prefix,
)


PARENT = [[1, 0, 0, 0, 0, 0, 0], [0, 1, 0, 0, 0, 0, 0]]
PROFILE = {"schema": "unit-profile-only", "encoder_identity": "unit-not-a-real-model"}


def observation(index, action, target):
    features = [0.1 + index / 20, 0.6, index / 20 - 0.5, 1.0, 0.0, 0.0]
    return dict(
        schema="hepta.observed-action-credit.v1",
        feature_profile=digest(PROFILE),
        features=features,
        feature_sha256=digest(features),
        executed_action=action,
        goal_error=target,
        decision_sha256=digest(["unit-decision", index]),
        outcome_sha256=digest(["unit-outcome", index]),
        source_group="unit/" + str(index),
    )


class SoftwareMaskedCreditTests(unittest.TestCase):
    def model(self):
        return ObservedActionRidge(
            width=6,
            actions=["left", "right"],
            feature_profile=digest(PROFILE),
            parent=PARENT,
            regularization=1.0,
        )

    def test_same_mask_svd_and_unobserved_output(self):
        rows = [observation(i, "left", i % 2 == 0) for i in range(7)]
        owner = self.model()
        for row in rows:
            owner.observe(row)
        actual = owner.solve()
        ordinary, cost = ordinary_svd(
            rows,
            parent=PARENT,
            regularization=1.0,
            actions=["left", "right"],
            profile=digest(PROFILE),
        )
        np.testing.assert_allclose(actual, ordinary, atol=1e-12, rtol=1e-12)
        np.testing.assert_array_equal(actual[1], PARENT[1])
        np.testing.assert_array_equal(owner.gram[1], np.eye(7))
        self.assertEqual(cost["observed_counts"], [7, 0])
        # Wrong shared Gram alters an output despite receiving no label.
        wrong = np.linalg.solve(owner.gram[0], owner.rhs[1])
        self.assertGreater(float(np.linalg.norm(wrong - actual[1])), 0.01)

    def test_missing_counterfactual_never_becomes_a_training_zero(self):
        pair = dict(
            features=[0.1, 0.3, -0.2, 1.0, 0.0, 0.0],
            actual_outcomes=[False, True],
            selected_visible_outcomes=[False, None],
            decision_sha256=digest("unit-decision"),
            original_outcome_sha256=[digest("unit-left"), digest("unit-right")],
            decision={"source_group": "unit/0"},
        )
        selected = observations_for([pair], digest(PROFILE))
        full = observations_for([pair], digest(PROFILE), full_oracle=True)
        self.assertEqual(
            [(r["executed_action"], r["goal_error"]) for r in selected],
            [("left", False)],
        )
        self.assertEqual(
            [(r["executed_action"], r["goal_error"]) for r in full],
            [("left", False), ("right", True)],
        )
        self.assertIsNone(pair["selected_visible_outcomes"][1])

    def test_source_prefix_stops_before_unrequested_confirmation_content(self):
        source = [
            {"operation_id": "op/1", "context": {"split": "train"}},
            {"operation_id": "op/2", "context": {"split": "development"}},
        ]
        raw = "".join(canonical(row) + "\n" for row in source).encode()
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "operations.jsonl"
            path.write_bytes(
                raw + b"This deliberately invalid tail must never be parsed.\n"
            )
            found, kept, receipt = operation_prefix(path, {"op/1", "op/2"})
        self.assertEqual(len(found), 2)
        self.assertEqual(kept, raw)
        self.assertEqual(receipt["parsed_bytes"], len(raw))
        self.assertEqual(receipt["parsed_confirmation_rows"], 0)

    def test_actual_cold_process_preserves_predictions_and_rejects_target_or_basis_substitution(
        self,
    ):
        rows = [
            observation(i, "left" if i % 2 else "right", i % 3 == 0) for i in range(8)
        ]
        owner = self.model()
        for row in rows:
            owner.observe(row)
        weights = owner.solve()
        request = dict(
            schema="hepta.masked-credit-next-input.v1",
            features=[0.2, 0.4, -0.2, 1.0, 0.0, 0.0],
            task_ids=[digest("left"), digest("right")],
            feature_profile_sha256=digest(PROFILE),
        )
        protocol = dict(parent=PARENT, actions=["left", "right"], regularization=1.0)
        with tempfile.TemporaryDirectory() as temporary:
            path, pin = save_bound_checkpoint(
                Path(temporary) / "model",
                model=owner,
                observations=rows,
                weights=weights,
                profile=PROFILE,
                protocol=protocol,
            )
            process = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "scripts.hepta_cells.software_credit_fit",
                    "--checkpoint",
                    str(path),
                    "--expected-sha",
                    pin,
                ],
                input=canonical(request),
                text=True,
                capture_output=True,
                timeout=30,
                cwd=Path(__file__).resolve().parents[1],
                env={**os.environ, "OPENBLAS_NUM_THREADS": "1"},
            )
            self.assertEqual(process.returncode, 0, process.stderr)
            response = json.loads(process.stdout)
            self.assertEqual(
                response["updated"],
                predict(weights, request["features"], request["task_ids"]),
            )
            self.assertEqual(
                response["restoration_cost"]["source_observations_replayed"], 8
            )
            self.assertEqual(response["new_feedback_observations"], 0)
            with self.assertRaisesRegex(ValueError, "never targets"):
                next_use(path, pin, {**request, "target": [0, 1]})
            with self.assertRaisesRegex(ValueError, "encoder or feature profile"):
                next_use(
                    path,
                    pin,
                    {**request, "feature_profile_sha256": digest("different-encoder")},
                )


if __name__ == "__main__":
    unittest.main()
