"""Synthetic field/identity fixtures only; no Torch, model, decoder, or owner run."""
import copy
import hashlib
import json
import unittest
from audio_owner_binding import freeze_binding, actual_text_payload, INPUT_CONTRACT_SHA256


def binding():
    digest = hashlib.sha256(b"synthetic identity").hexdigest()
    return dict(schema="hepta.omni.audio-text.owner-binding.v1", action="emit",
        requested_media_type="text/plain; charset=utf-8", session_id=7, decision_version=1,
        predecessor_version=0, state=0, remaining_refinements=0, remaining_units=9,
        value_bits=4602678819172646912, modeled_cost_units=2, worker_generation=3,
        maximum_tokens=32, deadline_ms=1000, request_id="fixture-request",
        reservation_id="fixture-reservation", observation_digest=digest, task_digest=digest,
        validator_digest=digest, model_digest=digest, model_manifest_digest=digest,
        payload_digest=INPUT_CONTRACT_SHA256)


class BindingTests(unittest.TestCase):
    def test_freezes_request_only_without_result_fields(self):
        original = binding()
        frozen = freeze_binding(original)
        original["request_id"] = "changed"
        self.assertEqual(frozen["request_id"], "fixture-request")
        self.assertNotIn("completed", frozen)

    def test_rejects_caller_completion_extra_and_boolean_integer(self):
        for key, value in (("completed", True), ("session_id", True)):
            invalid = binding(); invalid[key] = value
            with self.assertRaises(ValueError):
                freeze_binding(invalid)

    def test_rejects_wrong_payload_refine_and_unfunded_action(self):
        for key, value in (("payload_digest", "0"*64), ("action", "refine"),
                           ("modeled_cost_units", 10)):
            invalid = binding(); invalid[key] = value
            with self.assertRaises(ValueError):
                freeze_binding(invalid)

    def test_derives_payload_from_returned_utf8_without_mutation(self):
        report = self.report()
        before = copy.deepcopy(report)
        payload = actual_text_payload(report)
        raw = report["decoded_text"].encode("utf-8")
        self.assertEqual(payload["bytes"], len(raw))
        self.assertEqual(payload["sha256"], hashlib.sha256(raw).hexdigest())
        self.assertIsNone(payload["full_physical_mac"])
        self.assertFalse(payload["semantic_accuracy_evaluated"])
        self.assertEqual(report, before)

    def test_refuses_prior_failure_cleanup_and_mask(self):
        for key, value in (("error_type", "ExistingFailure"), ("cleanup_errors", ["failure"]),
                           ("remaining_masks", 1), ("nontext_media_positions", [0])):
            report = self.report(); report[key] = value
            before = copy.deepcopy(report)
            with self.assertRaises(ValueError):
                actual_text_payload(report)
            self.assertEqual(report, before)

    @staticmethod
    def report():
        return dict(passed=True, cleanup_errors=[], decoded_text="合成文本 fixture",
            generated_token_ids=[42]*32, generated_token_strings=["t"]*32,
            remaining_masks=0, nontext_media_positions=[])


if __name__ == "__main__":
    unittest.main()
