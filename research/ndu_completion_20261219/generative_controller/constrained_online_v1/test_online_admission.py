"""Artificial gate fixtures test admission; no fitted weights or labels are used."""
import copy
import hashlib
import json
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent/"ascii_mask_decoder")]
from mask_fsa import ConstraintError
from online_contract import (ARITHMETIC, CRITIC_PLAN_SHA, INFERENCE_SHA, PRIMARY, UNCERTAINTY_SHA,
                             admit, canonical_bytes)


def fixture():
    plan = json.loads((HERE/"PLAN_TEMPLATE.json").read_text())
    inputs = json.loads((HERE/"INPUTS.json").read_text())
    candidate = PRIMARY+"/lambda_1_10"
    gate = {"schema": "hepta.ndu.raw-constrained-online-gate.v1", "family": PRIMARY,
        "feature_family": "uncertainty10", "candidate": candidate, "critic_sha256": "0"*64,
        "critic_plan_sha256": CRITIC_PLAN_SHA, "method": "ndu", "variant": "raw", "eta": "1/256",
        "regularization": "1/10", "calibration_selection": {"candidate": candidate,
            "regularization": "1/10", "calibration_net_ce": "0.0", "within_tolerance_candidates": [candidate]},
        "features": plan["controller"]["features"], "heads": {key: {"weights": [0.0]*10} for key in ("stop", "refine")},
        "token_budget": 128, "refinement_reservation": 64, "log_moment_clips": {"stop": ["-1", "0"], "refine": ["-1", "64*eta"]},
        "tie_rule": "strict comparison; equality stops", "inference_source_sha256": INFERENCE_SHA,
        "uncertainty_source_sha256": UNCERTAINTY_SHA, "arithmetic_contract": ARITHMETIC, "sealed_targets_read": False}
    fixed = {"critic_sha256": "0"*64, "critic_plan_sha256": CRITIC_PLAN_SHA, "sealed_targets_read": False,
             "candidate_count": 36, "selected_family_count": 12, "admission_sha256": "0"*64}
    return plan, inputs, gate, fixed


def bind(plan, gate, fixed):
    gate_raw = canonical_bytes(gate)
    fixed["online_gate_sha256"] = hashlib.sha256(gate_raw).hexdigest()
    raw = {"INPUTS.json": (HERE/"INPUTS.json").read_bytes(), "ONLINE_GATE.json": gate_raw,
           "CRITICS_FIXED_BEFORE_TEST_SCORING.json": canonical_bytes(fixed)}
    identities = {name: {"bytes": len(value), "sha256": hashlib.sha256(value).hexdigest()} for name, value in raw.items()}
    plan["frozen_artifacts"] = identities
    return identities


class OnlineAdmissionTests(unittest.TestCase):
    def test_fixed_primary_and_masked_inputs_are_admitted(self):
        plan, inputs, gate, fixed = fixture()
        self.assertEqual(admit(plan, inputs, gate, fixed, bind(plan, gate, fixed)), inputs["packets"])

    def test_extra_fields_wrong_family_wrong_source_and_bad_weights_fail(self):
        for mutate in (lambda gate: gate.update(undeclared_payload="synthetic"),
                       lambda gate: gate.update(family="expected_value/uncertainty10/eta_1_256"),
                       lambda gate: gate.update(sealed_targets_read=True),
                       lambda gate: gate.update(inference_source_sha256="0"*64),
                       lambda gate: gate["heads"]["stop"].update(weights=[0.0]*7),
                       lambda gate: gate["heads"]["stop"].update(weights=[True]+[0.0]*9)):
            plan, inputs, gate, fixed = fixture()
            mutate(gate)
            with self.assertRaises(ConstraintError):
                admit(plan, inputs, gate, fixed, bind(plan, gate, fixed))

    def test_gate_marker_and_input_binding_fail_closed(self):
        for change in ("marker", "input_bytes", "packet_role", "frozen_artifacts"):
            plan, inputs, gate, fixed = fixture()
            identities = bind(plan, gate, fixed)
            if change == "marker":
                fixed["online_gate_sha256"] = "0"*64
            elif change == "input_bytes":
                plan["baseline_identity"]["input_bytes"] += 1
            elif change == "packet_role":
                inputs["packets"][0]["experimental_split"] = "train"
            else:
                plan["frozen_artifacts"] = copy.deepcopy(identities)
                plan["frozen_artifacts"]["ONLINE_GATE.json"]["sha256"] = "0"*64
            with self.subTest(change=change), self.assertRaises(ConstraintError):
                admit(plan, inputs, gate, fixed, identities)


if __name__ == "__main__":
    unittest.main()
