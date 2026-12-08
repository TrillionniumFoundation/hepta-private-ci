import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from .model_protocol import digest, file_sha
from .source_key_memory import SourceKeyMemory
from .source_memory_cold import load_checkpoint, probes
from .source_memory_service import SourceMemoryPolicyService, _write


FROZEN = Path(__file__).resolve().parents[2] / "qualification/cell-continuation-20261207/source-memory-confirmation-v1/frozen"
SHA = "53d73457b8365511452e2a642221e3b2f474a452606572d35dd64203244c5f99"


def public_request(name="known_training_good_bad"):
    saved, _ = load_checkpoint(FROZEN/"CHECKPOINT.json", SHA)
    request = json.loads((FROZEN/"COLD_REQUEST.json").read_text())
    pair = probes(saved, request, "alpha")[name]
    return dict(schema="hepta.software-inference-request.v1", request_id=name,
                candidates=[dict(candidate_id=f"candidate-{i}", view=row["public"])
                            for i, row in enumerate(pair)])


class SourceMemoryServiceTests(unittest.TestCase):
    def test_complete_artifacts_preserve_original_credit_and_nullable_risk(self):
        with tempfile.TemporaryDirectory() as tmp:
            services = [SourceMemoryPolicyService(FROZEN/"CHECKPOINT.json", SHA, Path(tmp)/str(i))
                        for i in range(2)]
            left, right = services
            self.assertEqual(left.artifact_shas, right.artifact_shas)
            self.assertEqual(left.state_shas, right.state_shas)
            self.assertEqual(left.plan["mode_order"], ["identity", "alpha"])
            for mode in left.modes:
                artifact = json.loads((left.directory/f"POLICY-{mode}.json").read_text())
                self.assertEqual(artifact["learning_provenance"], "DatasetDerived")
                self.assertEqual(len(artifact["memory"]["training_records"]), 60)
                self.assertEqual(artifact["calibration"], left.saved["calibration"])
                self.assertIsNone(artifact["neural_encoder_identity"])
                self.assertIsNone(artifact["qualified_risk"])
                self.assertEqual(artifact["domain_assessment"]["status"], "UNBOUND")
                self.assertEqual(artifact["domain_sidecar_sha256"],
                                 file_sha(left.directory/f"DOMAIN-{mode}.json"))
            request = public_request()
            result = left.predict(request)
            other = right.predict(request)
            self.assertEqual(result["status"], "COMPLETED")
            self.assertEqual(result["evaluation_policies"], other["evaluation_policies"])
            self.assertEqual(result["predictions"], other["predictions"])
            self.assertEqual(result["inference_cost"]["count_memory_attempts"], 4)
            self.assertEqual(result["inference_cost"]["count_memory_returns"], 4)
            self.assertEqual(result["inference_cost"]["actual_model_forwards"], 0)
            self.assertEqual(len(result["evaluation_records"]), 4)
            for mode in left.modes:
                self.assertEqual(digest(left.memories[mode].snapshot()), left.state_shas[mode])
                self.assertIsNone(result["predictions"][mode]["qualified_risk"])
            with self.assertRaises(ValueError):
                left.predict(request)
            self.assertEqual(left.attempted, 4)

    def test_unknown_raw_risk_stays_null_and_public_boundary_rejects_hidden_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            service = SourceMemoryPolicyService(FROZEN/"CHECKPOINT.json", SHA, Path(tmp)/"service")
            result = service.predict(public_request("original_development"))
            for mode in service.modes:
                selection = result["predictions"][mode]["selection"]
                self.assertEqual(selection["decision"], "unqualified_defer")
                self.assertIsNone(selection["selected_risk"])
                self.assertIsNone(result["predictions"][mode]["qualified_risk"])
            hidden = public_request()
            hidden["candidates"][0]["view"]["goal_error"] = False
            with self.assertRaises(ValueError):
                service.predict(hidden)
            self.assertEqual(service.attempted, 4)

    def test_partial_actual_forecast_failure_cannot_publish_complete_policies(self):
        with tempfile.TemporaryDirectory() as tmp:
            service = SourceMemoryPolicyService(FROZEN/"CHECKPOINT.json", SHA, Path(tmp)/"service")
            original = SourceKeyMemory.forecast
            calls = []
            def fourth_fails(memory, public):
                calls.append((memory.mode, digest(public)))
                if len(calls) == 4:
                    raise RuntimeError("injected fourth query failure")
                return original(memory, public)
            with patch.object(SourceKeyMemory, "forecast", fourth_fails):
                result = service.predict(public_request())
            self.assertEqual(result["status"], "FAILED")
            self.assertEqual(result["evaluation_policies"], {})
            self.assertEqual(set(result["partial_policies"]), {"identity"})
            self.assertEqual(result["inference_cost"]["count_memory_attempts"], 4)
            self.assertEqual(result["inference_cost"]["count_memory_returns"], 3)
            self.assertIsNone(result["inference_cost"]["complete_policy_queries"])
            self.assertEqual([r["status"] for r in result["evaluation_records"]],
                             ["RETURNED"]*3 + ["FAILED"])
            self.assertTrue((service.directory/"requests/0001/OBSERVATION.json").is_file())
            self.assertFalse(result["effect_authority"])

    def test_restore_failures_keep_actual_attempt_and_partial_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaises(ValueError):
                SourceMemoryPolicyService(FROZEN/"CHECKPOINT.json", "0"*64, root/"wrong-sha")
            fail = json.loads((root/"wrong-sha/RESTORE_FAILED.json").read_text())
            self.assertEqual(fail["phase"], "complete_checkpoint_restore")
            self.assertEqual(fail["partial_artifact_sha256"], {})
            def failed_publication(path, value):
                if Path(path).name == "POLICY-alpha.json":
                    raise OSError("injected publication failure")
                return _write(path, value)
            with patch("experiments.verification_cell_verify1.source_memory_service._write", failed_publication):
                with self.assertRaises(OSError):
                    SourceMemoryPolicyService(FROZEN/"CHECKPOINT.json", SHA, root/"partial")
            fail = json.loads((root/"partial/RESTORE_FAILED.json").read_text())
            self.assertEqual(fail["phase"], "complete_policy_artifacts")
            self.assertEqual(set(fail["partial_artifact_sha256"]), {"identity"})
            self.assertEqual(set(fail["partial_domain_sha256"]), {"identity", "alpha"})
            self.assertFalse((root/"partial/PLAN.json").exists())

    def test_calibration_drift_during_actual_queries_blocks_complete_policy(self):
        with tempfile.TemporaryDirectory() as tmp:
            service = SourceMemoryPolicyService(FROZEN/"CHECKPOINT.json", SHA, Path(tmp)/"service")
            original = SourceKeyMemory.forecast
            def change_mapping(memory, public):
                value = original(memory, public)
                if service.attempted == 4:
                    mapping = service.saved["calibration"]
                    mapping["bias"] += 0.5
                    mapping["sha256"] = digest({k: v for k, v in mapping.items() if k != "sha256"})
                return value
            with patch.object(SourceKeyMemory, "forecast", change_mapping):
                result = service.predict(public_request())
            self.assertEqual(result["status"], "FAILED")
            self.assertEqual(result["inference_cost"]["count_memory_returns"], 4)
            self.assertEqual(result["evaluation_policies"], {})
            self.assertIsNone(result["inference_cost"]["complete_policy_queries"])

    def test_changed_frozen_state_or_calibration_fails_before_queries(self):
        for target in ("state", "calibration"):
            with self.subTest(target=target), tempfile.TemporaryDirectory() as tmp:
                service = SourceMemoryPolicyService(FROZEN/"CHECKPOINT.json", SHA, Path(tmp)/"service")
                if target == "state":
                    next(iter(service.memories["alpha"].counts.values()))["errors"] += 1
                else:
                    service.saved["calibration"] = copy.deepcopy(service.saved["calibration"])
                    service.saved["calibration"]["bias"] += 0.1
                result = service.predict(public_request())
                self.assertEqual(result["status"], "FAILED")
                self.assertEqual(result["inference_cost"]["count_memory_attempts"], 0)
                self.assertEqual(result["evaluation_policies"], {})


if __name__ == "__main__":
    unittest.main()
