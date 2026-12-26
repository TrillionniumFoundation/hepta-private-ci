"""Synthetic orchestration/admission tests; no Torch or private model is loaded."""

import importlib.util
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np

import full_parameter_probe as probe
import launch_registered as launcher
from parameter_identity import FullParameterIdentity
from test_parameter_state import FakeModel, FakeTensor, fake_torch

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("full_inverse_test_frozen_forward", HERE.parent / "calibration_forward/calibration_forward.py")
forward_helpers = importlib.util.module_from_spec(spec)
spec.loader.exec_module(forward_helpers)


def synthetic_fixture():
    contexts = np.arange(32, dtype=np.int64).reshape(16, 2)
    panels = {"adaptation_calibration": {"contexts": np.array([[0, 1], [1, 2]], dtype=np.int64),
                                        "labels": np.array([0, 1], dtype=np.int64)},
              "protection_calibration": {"contexts": contexts, "labels": np.arange(16, dtype=np.int64) % 3}}
    protocol = {"observation_rows": [0, 1], "protection_rows": list(range(16)),
                "batch": 16, "vocabulary": 3, "rank_relative_tolerance": 1e-10, "condition_limit": 1e8,
                "methods": ["inverse", "gradient_ray"],
                "arms": [{"name": name, "epsilon": eps, "r": [eps, eps]} for name, eps in
                    (("epsilon_1e-3", 0.001), ("epsilon_1e-2", 0.01), ("epsilon_5e-2", 0.05))]}
    return FakeModel(), panels, protocol


def toy_logits(model, contexts):
    a, b = model.params["backbone.weight"].array.astype(np.float64)
    h = float(model.params["embed_out.weight"].array[0])
    code = contexts[:, 0]
    return np.column_stack((a + b * b + 0.01 * code, h * (1 + code % 2),
                            np.full(len(code), -0.2 + 0.3 * b))).astype(np.float32)


def mock_observation(model, contexts, labels, protocol, counts, stage, with_grad):
    model.bufs["rotary.inv_freq"].array += np.float32(0.125)
    logits = toy_logits(model, contexts)
    shifted = logits.astype(np.float64) - logits.max(axis=1)[:, None]
    logp = shifted - np.log(np.exp(shifted).sum(axis=1))[:, None]
    counts.setdefault("forward_stages", {})[stage] = {"calls_started": 1, "calls_completed": 1,
        "prompts_started": len(labels), "input_token_visits_started": int(contexts.size), "mock": True}
    return FakeTensor(logp[np.arange(len(labels)), labels], requires_grad=with_grad), logits


def mock_analytic_jacobian(model, panels, counts):
    contexts, labels = panels["adaptation_calibration"]["contexts"], panels["adaptation_calibration"]["labels"]
    logits = toy_logits(model, contexts).astype(np.float64)
    probabilities = np.exp(logits - logits.max(axis=1)[:, None])
    probabilities /= probabilities.sum(axis=1)[:, None]
    b = float(model.params["backbone.weight"].array[1])
    rows = []
    for index, label in enumerate(labels):
        dz = np.array([[1.0, 2 * b, 0.0], [0.0, 0.0, 1.0 + contexts[index, 0] % 2], [0.0, 0.3, 0.0]])
        rows.append(dz[label] - probabilities[index] @ dz)
    counts["autograd"] = {"calls_started": 2, "calls_completed": 2, "mock_analytic_derivatives": True}
    full = np.asarray(rows)
    return {"backbone.weight": full[:, :2].copy(), "embed_out.weight": full[:, 2:].copy()}


class FullProbeFlowTest(unittest.TestCase):
    def setUp(self):
        scope = patch.dict(sys.modules, {"torch": fake_torch()})
        scope.start()
        self.addCleanup(scope.stop)

    def run_mock(self, root, model, panels, protocol, collector=mock_observation):
        identity, counts, progress = FullParameterIdentity(model), {}, {}
        def gradients(observations, parameters, counter):
            self.assertEqual(list(parameters), list(model.params))
            self.assertTrue(all(value.requires_grad for value in parameters.values()))
            return mock_analytic_jacobian(model, panels, counter)
        with patch.object(probe, "collect_observation", side_effect=collector), patch.object(probe, "full_jacobian", side_effect=gradients):
            result = probe.run_probe(model, identity, panels, protocol, forward_helpers, root, counts, progress)
        return result, identity

    def test_all_six_fixed_arms_use_all_parameters_and_restore_full_state(self):
        model, panels, protocol = synthetic_fixture()
        with tempfile.TemporaryDirectory() as temporary:
            result, identity = self.run_mock(Path(temporary), model, panels, protocol)
            self.assertTrue(result["all_registered_arms_evaluated"])
            self.assertEqual(len(result["arms"]), 6)
            self.assertEqual(sum(row["calls_completed"] for row in result["counts"]["forward_stages"].values()), 14)
            self.assertEqual(result["counts"]["autograd"]["calls_completed"], 2)
            self.assertEqual(len(result["jacobian_artifacts"]), 2)
            self.assertEqual(len(identity.restorations), 9)
            for report in result["arms"].values():
                self.assertTrue(report["parent_restoration_verified"])
                self.assertEqual(report["parent_log_probs"], result["parent_log_probs"])
                self.assertGreater(report["installation"]["summary"]["backbone_changed_storage_words"], 0)
                self.assertGreater(report["installation"]["summary"]["head_changed_storage_words"], 0)
                self.assertLess(report["diagnostics"]["decomposition_roundoff_norm"], 1e-14)
                self.assertTrue(report["artifact"]["exact_readback_verified"])
                self.assertEqual(report["protection"]["rows"], 16)
            self.assertTrue(identity.check_parent())
            self.assertFalse(result["standard_multistep_backprop_training_speed_comparison"])

    def test_forward_failure_after_installation_restores_buffers_and_all_parameters(self):
        model, panels, protocol = synthetic_fixture()
        identity, counts, progress = FullParameterIdentity(model), {}, {}
        def fail_in_protection(*args, **kwargs):
            if args[5] == "epsilon_1e-3__inverse/protection_forward":
                model.bufs["position_index"].array[:] = -77
                raise RuntimeError("synthetic installed forward failed")
            return mock_observation(*args, **kwargs)
        with tempfile.TemporaryDirectory() as temporary:
            with patch.object(probe, "collect_observation", side_effect=fail_in_protection), patch.object(probe, "full_jacobian", side_effect=lambda *args: mock_analytic_jacobian(model, panels, counts)):
                with self.assertRaisesRegex(RuntimeError, "installed forward failed"):
                    probe.run_probe(model, identity, panels, protocol, forward_helpers, Path(temporary), counts, progress)
            self.assertTrue(identity.check_parent())
            self.assertTrue(identity.installations[0]["restoration_verified"])
            self.assertTrue((Path(temporary) / "JACOBIAN.json").is_file())
            self.assertFalse((Path(temporary) / "epsilon_1e-3__inverse.json").exists())

    def test_invalid_fixed_target_skips_without_reselection_or_installation(self):
        model, panels, protocol = synthetic_fixture()
        def target_near_zero(*args, **kwargs):
            values, logits = mock_observation(*args, **kwargs)
            if args[6]:
                values = FakeTensor(np.array([-0.0001, -1.0]), requires_grad=True)
            return values, logits
        with tempfile.TemporaryDirectory() as temporary:
            result, identity = self.run_mock(Path(temporary), model, panels, protocol, target_near_zero)
            self.assertFalse(result["all_registered_arms_evaluated"])
            self.assertEqual(len(identity.installations), 0)
            self.assertTrue(all(not arm["evaluated"] and not arm["target_admission"]["admitted"] for arm in result["arms"].values()))
            self.assertEqual(result["observation_rows"], [0, 1])
            self.assertEqual(len(result["counts"]["forward_stages"]), 2)
            self.assertTrue(identity.check_parent())

    def test_source_admission_rejects_changed_bytes_and_existing_bytecode(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve() / "full_parameter_inverse"
            root.mkdir()
            for name in launcher.SOURCE_NAMES:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes((HERE / name).read_bytes())
            manifest = {"schema": "pft.full-parameter-inverse.source-freeze.v1",
                        "files": {name: launcher.sha(root / name) for name in launcher.SOURCE_NAMES}}
            launcher.write_json(root / "SOURCE_FREEZE.json", manifest)
            digest = launcher.sha(root / "SOURCE_FREEZE.json")
            receipt = launcher.verify_bundle(root, digest)
            self.assertTrue(receipt["verification_before_ml_interpreter_start"])
            (root / "__pycache__").mkdir()
            with self.assertRaisesRegex(ValueError, "bytecode-free"):
                launcher.verify_bundle(root, digest)
            (root / "__pycache__").rmdir()
            (root / "inverse_math.py").write_text("changed source\n")
            with self.assertRaisesRegex(ValueError, "source SHA mismatch"):
                launcher.verify_bundle(root, digest)


if __name__ == "__main__":
    unittest.main()
