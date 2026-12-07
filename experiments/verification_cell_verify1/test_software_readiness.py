"""Admission negatives only; synthetic report values are not scientific data."""

import copy
import json
from pathlib import Path
import unittest

from .software_readiness import assess


class ReadinessTests(unittest.TestCase):
    def test_noninferiority_and_missing_results_hold(self):
        root = Path(__file__).resolve().parents[2]
        policy = json.loads((root/"qualification/cell-continuation-20261207/bounded-readiness-v1/POLICY.json").read_text())
        report = dict(schema="hepta.software-finite-qualification.v1", status="FINITE_MEASUREMENTS",
            original_audit={"all_gates_pass": True}, heldout_rows=60, source_groups=12,
            source_groups_per_context=dict(numeric=4, sequence=4, text=4),
            observation_status=dict(planned_cases=180, observed_cases=180, attempted_cases=180, failed_cases=0, not_run_cases=0),
            calibration=dict(ece=.05, metrics=dict(brier=.17), bins=[{}]*10),
            training_prior_baseline=dict(confirmation_metrics=dict(brier=.16)),
            semantic_ood=dict(status="NOT_MEASURED", measured_false_acceptance_ppm=None))
        self.assertEqual(assess(policy, report)["status"], "MEASUREMENTS_PASS")
        for mutation in ("brier", "missing", "context", "fabricated_ood", "authority"):
            changed, gate = copy.deepcopy(report), copy.deepcopy(policy)
            if mutation == "brier":
                changed["calibration"]["metrics"]["brier"] = .181
            elif mutation == "missing":
                changed["observation_status"]["not_run_cases"] = 1
            elif mutation == "context":
                changed["source_groups_per_context"]["text"] = 3
            elif mutation == "fabricated_ood":
                changed["semantic_ood"]["measured_false_acceptance_ppm"] = 0
            else:
                gate["authority"]["artifact_adoption_permission"] = True
            with self.subTest(mutation=mutation):
                outcome = assess(gate, changed)
                self.assertEqual(outcome["status"], "HOLD")
                self.assertFalse(outcome["eligibility_for_independent_selection"])


if __name__ == "__main__":
    unittest.main()
