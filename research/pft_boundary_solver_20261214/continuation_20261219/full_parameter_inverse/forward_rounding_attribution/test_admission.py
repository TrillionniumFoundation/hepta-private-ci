"""Tiny file/NumPy admission checks; no Torch, model, AD, or remote call."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

import numpy as np

HERE = Path(__file__).resolve().parent
def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

admission = load("attribution_test_admission", HERE / "admission.py")
runner = load("attribution_test_runner", HERE / "run_attribution.py")


def write(root, name, raw):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    return {"filename": name, "file_bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def json_bytes(value):
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()


class HistoryFixture:
    def __init__(self, root):
        self.root = root
        self.parent_sha = "a" * 64
        names = ["epsilon_1e-3__inverse", "epsilon_1e-2__inverse", "epsilon_5e-2__inverse"]
        self.protocol = {"correction_run_directory": str(root),
            "correction_result_filename": "FROZEN_J_CORRECTION_RESULT.json",
            "correction_source_freeze_sha256": "b" * 64, "reference_result_sha256": "c" * 64,
            "old_inverse_arm_names": names, "epsilon_order": [0.001, 0.01, 0.05],
            "point_indices": [0, 11], "vocabulary": 3, "expected_parameter_tensors": 1,
            "stored_coefficient_residual_relative_tolerance": 1e-12}
        self.reference = {"experiment": {"state_identity": {"full_parameter_buffer_sha256": self.parent_sha},
            "gram": [[1.0, 0.0], [0.0, 1.0]], "jacobian_artifacts": [{"name": "weight"}]}}
        self.core = {"schema": "pft.frozen-j-correction.core-result.v1", "protocol_completed": True,
            "parent_parameters_and_buffers_restored": True, "parent_parameter_buffer_sha256": self.parent_sha,
            "reference_result_sha256": "c" * 64, "arms": {}}
        for arm_index, (arm, epsilon) in enumerate(zip(names, self.protocol["epsilon_order"])):
            points = [{} for _ in range(12)]
            for index in (0, 11):
                label = arm + "__point_%02d" % index
                state = ("%064x" % (1 + arm_index * 12 + index))
                values = np.array([-2.0 + epsilon, -3.0 + epsilon], dtype=np.float64)
                observation = self.observation("OBSERVATIONS/" + label + ".npz", values)
                installation = {"arm": label, "status": "installed", "restoration_verified": True,
                    "installed_parameter_buffer_sha256": state,
                    "summary": {"per_parameter": [{"name": "weight", "exact_word_readback_verified": True}]}}
                record = write(root, "correction/INSTALLATION_DETAILS/" + label + ".json", json_bytes(installation))
                record["filename"] = record["filename"].removeprefix("correction/")
                points[index] = {"index": index, "label": label, "section_z": [epsilon, epsilon],
                    "dual_coefficients": [epsilon, epsilon], "actual_log_probs": values.tolist(),
                    "installed_parameter_buffer_sha256": state, "model_forward_completed": True,
                    "parent_restored": True, "state_before_install": self.parent_sha,
                    "restored_parameter_buffer_sha256": self.parent_sha,
                    "observation": {"artifact": observation, "parameter_buffer_sha256": state},
                    "installation_details_artifact": record}
            self.core["arms"][arm] = {"epsilon": epsilon, "parent_restored": True, "points": points}
        for name in ("parent_before", "parent_after"):
            values = np.array([-2.0, -3.0], dtype=np.float64)
            self.core[name] = {"log_probs": values.tolist(), "parameter_buffer_sha256": self.parent_sha,
                              "artifact": self.observation("OBSERVATIONS/" + name + ".npz", values)}
        self.reseal()

    def observation(self, name, values, dtype=np.float32):
        import io
        logits = np.arange(6, dtype=dtype).reshape(2, 3)
        buffer = io.BytesIO()
        np.savez_compressed(buffer, log_probs=values, logits=logits)
        item = write(self.root, "correction/" + name, buffer.getvalue())
        item.update(filename=name, array_bytes=values.nbytes + logits.nbytes, exact_readback_verified=True)
        return item

    def reseal(self):
        core_item = write(self.root, "correction/CORRECTION_RESULT.json", json_bytes(self.core))
        self.protocol.update(correction_core_result_sha256=core_item["sha256"],
                             correction_core_result_bytes=core_item["file_bytes"])
        arms = copy.deepcopy(self.core["arms"])
        for arm in arms.values():
            for point in arm["points"]:
                if not point:
                    continue
                point["observation_artifact"] = admission.prefixed(point["observation"]["artifact"])
                point["installation_details_artifact"] = admission.prefixed(point["installation_details_artifact"])
        self.main = {"schema": "pft.frozen-j-correction.execution-result.v1",
            "protocol_completed": True, "complete": False, "all_targets_solved": False,
            "parent_parameters_and_buffers_restored": True, "initial_parent_state_verified": True,
            "source_manifest_sha256": "b" * 64, "reference_result_sha256": "c" * 64,
            "correction_result_artifact": core_item, "summary": {"arms": arms,
            "parent_before_log_probs": self.core["parent_before"]["log_probs"],
            "parent_after_log_probs": self.core["parent_after"]["log_probs"]}}
        item = write(self.root, self.protocol["correction_result_filename"], json_bytes(self.main))
        self.protocol["correction_result_sha256"] = item["sha256"]

    def admit(self):
        return admission.admit_correction(self.root, self.protocol, self.reference)


class AdmissionTests(unittest.TestCase):
    def test_exact_fixed_six_points_even_when_old_targets_were_unsolved(self):
        with tempfile.TemporaryDirectory() as temporary:
            fixture = HistoryFixture(Path(temporary))
            bundle = fixture.admit()
            self.assertFalse(bundle["result"]["complete"])
            self.assertEqual([(p["arm"], p["index"]) for p in bundle["points"]],
                [(a, i) for a in fixture.protocol["old_inverse_arm_names"] for i in (0, 11)])
            self.assertEqual(len(bundle["admission"]["records"]), 16)
            self.assertEqual(bundle["admission"]["new_section_linear_solves"], 0)
            self.assertFalse(bundle["points"][0]["historical_logits"].flags.writeable)
            admission.recheck_historical(bundle["admission"])
            self.assertNotIn("torch", sys.modules)

    def test_no_substitute_for_missing_twelfth_point_and_no_coefficient_resolve(self):
        with tempfile.TemporaryDirectory() as temporary:
            fixture = HistoryFixture(Path(temporary))
            name = fixture.protocol["old_inverse_arm_names"][0]
            fixture.core["arms"][name]["points"].pop()
            fixture.reseal()
            with self.assertRaisesRegex(ValueError, "no fallback"):
                fixture.admit()
        with tempfile.TemporaryDirectory() as temporary:
            fixture = HistoryFixture(Path(temporary))
            name = fixture.protocol["old_inverse_arm_names"][0]
            fixture.core["arms"][name]["points"][11]["dual_coefficients"] = [1.0, 1.0]
            fixture.reseal()
            with self.assertRaisesRegex(ValueError, "no re-solve"):
                fixture.admit()

    def test_historical_raw_sha_and_F32_schema_are_independent_gates(self):
        with tempfile.TemporaryDirectory() as temporary:
            fixture = HistoryFixture(Path(temporary))
            first = fixture.core["arms"][fixture.protocol["old_inverse_arm_names"][0]]["points"][0]
            path = fixture.root / "correction" / first["observation"]["artifact"]["filename"]
            path.write_bytes(path.read_bytes() + b"altered")
            with self.assertRaisesRegex(ValueError, "artifact bytes differ"):
                fixture.admit()
        with tempfile.TemporaryDirectory() as temporary:
            fixture = HistoryFixture(Path(temporary))
            first = fixture.core["arms"][fixture.protocol["old_inverse_arm_names"][0]]["points"][0]
            values = np.asarray(first["actual_log_probs"], dtype=np.float64)
            first["observation"]["artifact"] = fixture.observation(
                first["observation"]["artifact"]["filename"], values, dtype=np.float64)
            fixture.reseal()
            with self.assertRaisesRegex(ValueError, "dtype/shape"):
                fixture.admit()

    def test_module_file_binding_rejects_identical_bytes_at_unadmitted_path(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            expected, alternate = root / "expected.py", root / "other.py"
            expected.write_bytes(b"# tiny module fixture\n")
            alternate.write_bytes(expected.read_bytes())
            item = {"module": "fixture.module", "path": str(expected),
                    "bytes": expected.stat().st_size, "sha256": admission.sha(expected)}
            receipt = {"runtime_files": {item["module"]: {key: item[key] for key in ("path", "bytes", "sha256")}}}
            with patch.object(admission.importlib, "import_module", return_value=types.SimpleNamespace(__file__=str(expected))):
                bound = admission.bind_installed_sources({"installed_transformers_sources": [item]}, receipt)
                self.assertTrue(bound[item["module"]]["bound_after_import"])
            with patch.object(admission.importlib, "import_module", return_value=types.SimpleNamespace(__file__=str(alternate))):
                with self.assertRaisesRegex(ValueError, "does not bind"):
                    admission.bind_installed_sources({"installed_transformers_sources": [item]}, receipt)

    def test_auxiliary_budget_rejects_before_creating_another_file(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "already.bin").write_bytes(b"x" * (3 * 1024**2 - 8))
            with self.assertRaisesRegex(ValueError, "auxiliary budget"):
                admission.write_auxiliary(root, "NEXT.json", {"value": "more than eight bytes"})
            self.assertFalse((root / "NEXT.json").exists())

    def test_count_and_restoration_gate_does_not_reclassify_control_mismatch(self):
        points = [{"label": "fixed_%d" % i} for i in range(6)]
        totals = {kind: {"calls_started": count, "calls_completed": count,
            "prompts_started": 2*count, "input_token_visits_started": 256*count}
            for kind, count in (("clone", 14), ("original_f32", 2))}
        core = {"schema": "pft.forward-rounding-attribution.core-result.v1",
            "complete": True, "protocol_completed": True, "parent_parameters_and_buffers_restored": True,
            "original_parent_unchanged": True, "clone_parameters_and_buffers_restored": True,
            "forward_totals": totals, "points": points, "parent_controls": dict.fromkeys(range(4)),
            "counts": {"new_reverse_autograd_calls": 0, "new_jvp_calls": 0, "new_section_linear_solves": 0,
                       "clone_installations_started": 12, "clone_installations_completed": 12},
            "original_model_candidate_installations": 0,
            "raw_parameter_arrays_saved": False, "control_consistency": {"path_control_qualified": False}}
        valid = runner.validate_counts(core, {}, {"points": points})
        self.assertEqual(valid["ordinary_calls"], 16)
        altered = copy.deepcopy(core)
        altered["forward_totals"]["clone"]["calls_started"] = 15
        with self.assertRaisesRegex(ValueError, "forward count"):
            runner.validate_counts(altered, {}, {"points": points})
        altered = copy.deepcopy(core)
        altered["clone_parameters_and_buffers_restored"] = False
        with self.assertRaisesRegex(ValueError, "restoration/state"):
            runner.validate_counts(altered, {}, {"points": points})


if __name__ == "__main__":
    unittest.main()
