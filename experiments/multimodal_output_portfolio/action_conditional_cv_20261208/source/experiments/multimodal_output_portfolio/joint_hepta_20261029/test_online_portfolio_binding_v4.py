"""The formal adapter rejects generic-but-unregistered numeric regressors."""

from dataclasses import replace
import json
import unittest

import numpy as np

from .fit_online_portfolio_v4 import PARENT_TRAIN_SHA256
from .online_portfolio_binding_v4 import validate_registered_head
from .portfolio_ridge_v4 import PortfolioRidgeV4


class OnlineBindingTests(unittest.TestCase):
    def test_Q41_requires_exact_ridge_output_count_population_and_fit_origin(self):
        head = PortfolioRidgeV4(np.zeros(3), np.ones(3), np.zeros((3, 41)), np.ones(41), 32, 41)
        validate_registered_head(head, "initial_public_q41", width=3)
        for changed in (replace(head, ridge=.01), replace(head, training_rows=31),
                        replace(head, origin_json='{"kind":"manually_chosen"}')):
            with self.assertRaises(ValueError):
                validate_registered_head(changed, "initial_public_q41", width=3)
        with self.assertRaises(ValueError):
            validate_registered_head(head, "initial_public_q41", width=4)

    def test_valid_hex_provenance_does_not_substitute_for_actual_parent_Q5_array_pins(self):
        origin = {"kind": "explicit_parent_q5_numeric_import", "parent_train_freeze_sha256": PARENT_TRAIN_SHA256,
            "parent_parameters_file_sha256": "a" * 64, "parent_schema": "hepta.sampled-innovation.public-ridge.v3",
            "old_execution_profile_restored": False}
        head = PortfolioRidgeV4(np.zeros(3), np.ones(3), np.zeros((3, 5)), np.ones(5), 128, 5,
                                origin_json=json.dumps(origin))
        parent = {"parameters_file_sha256": "a" * 64, "schema": origin["parent_schema"],
                  "parameter_sha256": head.receipt()["parameter_sha256"]}
        validate_registered_head(head, "paid_prefix_innovation_q5", width=3, parent_q5_receipt=parent)
        changed = replace(head, weights=np.ones((3, 5)))
        for candidate, receipt in ((changed, parent), (head, None),
                (head, {**parent, "parameters_file_sha256": "b" * 64})):
            with self.assertRaises(ValueError):
                validate_registered_head(candidate, "paid_prefix_innovation_q5", width=3, parent_q5_receipt=receipt)
        with self.assertRaises(ValueError):
            validate_registered_head(replace(head, origin_json=json.dumps({**origin,
                "parent_train_freeze_sha256": "c" * 64})), "paid_prefix_innovation_q5", width=3, parent_q5_receipt=parent)


if __name__ == "__main__":
    unittest.main()
