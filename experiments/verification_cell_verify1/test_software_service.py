import copy
import json
import unittest

from .model_protocol import digest
from .software_readouts import fit_readouts, fit_calibration
from .software_service import BUNDLE_SCHEMA, REQUEST_SCHEMA, unique_object, validate_bundle, validate_request
from .software_tasks import cases


class LiveBoundaryTests(unittest.TestCase):
    def test_predict_rejects_labels_and_cross_task_or_repeated_candidates(self):
        panel = cases("train", 1)
        pair = [case for case in panel if case["source_group"] == panel[0]["source_group"]][:2]
        request = dict(schema=REQUEST_SCHEMA, request_id="host/run/1", candidates=[
            dict(candidate_id=case["task_id"], view=case["public"]) for case in pair])
        self.assertEqual(validate_request(request), request)
        for key in ("target", "outcome", "split", "fault"):
            corrupted = copy.deepcopy(request)
            corrupted["candidates"][0]["view"][key] = 0
            with self.assertRaises(ValueError):
                validate_request(corrupted)
        corrupted = copy.deepcopy(request)
        corrupted["candidates"][1] = corrupted["candidates"][0]
        with self.assertRaises(ValueError):
            validate_request(corrupted)
        corrupted = copy.deepcopy(request)
        corrupted["candidates"][1]["view"]["specification"] += " A different task."
        with self.assertRaises(ValueError):
            validate_request(corrupted)
        with self.assertRaises(ValueError):
            json.loads('{"request_id":"one","request_id":"two"}', object_pairs_hook=unique_object)

    def test_real_fitted_parameter_bytes_are_required_for_live_checkpoint(self):
        # These small numeric unit rows are not claimed to be language-model features.
        rows = [dict(task_id=str(i), split="train", source_group=str(i//2),
                     features=[float(i), float(i%3)], target=[float(i%2)]) for i in range(12)]
        heads = fit_readouts(rows, "unit-base")
        mapping = fit_calibration([0.2, 0.7, 0.4, 0.8], [0.0, 1.0, 0.0, 1.0], ["a", "b", "c", "d"])
        bundle = dict(schema=BUNDLE_SCHEMA, encoder_identity={"unit": True}, base_sha256="unit-base",
                      heads=heads[:2], calibration=mapping, source_plan_sha256=digest("unit"), target="goal_error")
        validate_bundle(bundle)
        for key in ("coefficients", "mean", "scale"):
            changed = copy.deepcopy(bundle)
            changed["heads"][0][key][0] += 0.25
            with self.assertRaises(ValueError):
                validate_bundle(changed)
        changed = {**bundle, "target": "selected_action"}
        with self.assertRaises(ValueError):
            validate_bundle(changed)


if __name__ == "__main__":
    unittest.main()
