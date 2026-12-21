"""Synthetic/mocked runner verification; no registered archive or model is read."""
import contextlib
import importlib.util
import json
import math
import os
from pathlib import Path
import sys
import tempfile
import types
import unittest
import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, ROOT / filename)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module
helpers = load("review_helpers", "runner_helpers.py")
inherited_path = ROOT.parent / "probability_resume_v2" / "run_model_experiment.py"
if not inherited_path.is_file():
    inherited_path = ROOT / "inherited_runtime.py"
inherited = load("review_inherited", inherited_path)
runner = load("review_runner", "run_model_experiment.py")
wrapper = load("review_wrapper", "execute_registered.py")

class Tensor:
    def __init__(self, value):
        self.value = np.asarray(value)
    @property
    def shape(self):
        return self.value.shape
    @property
    def dtype(self):
        return self.value.dtype
    def detach(self):
        return self
    def cpu(self):
        return self
    def contiguous(self):
        return self
    def clone(self):
        return Tensor(self.value.copy())
    def numpy(self):
        return self.value
    def numel(self):
        return self.value.size
    def data_ptr(self):
        return id(self.value)
    def copy_(self, other):
        self.value[...] = other.value
        return self
    def index_copy_(self, axis, index, source):
        assert axis == 0
        self.value[index.value] = source.value
        return self

fake_torch = types.SimpleNamespace(from_numpy=Tensor, no_grad=contextlib.nullcontext)
class Model:
    def __init__(self):
        self.embed_out = types.SimpleNamespace(weight=Tensor(np.zeros((4, 2), dtype=np.float32)), bias=None)
        self.backbone = Tensor(np.array([7., 8.], dtype=np.float32))
        self.nonpersistent = Tensor(np.array([4., 5.], dtype=np.float32))
        self.config = types.SimpleNamespace(tie_word_embeddings=False, eos_token_id=0)
        self.gpt_neox = types.SimpleNamespace(embed_in=types.SimpleNamespace(weight=self.backbone))
    def eval(self):
        return self
    def requires_grad_(self, value):
        assert value is False
        return self
    def parameters(self):
        return (tensor for _, tensor in self.named_parameters())
    def named_parameters(self):
        return iter([("embed_out.weight", self.embed_out.weight), ("backbone.weight", self.backbone)])
    def named_buffers(self):
        return iter([("nonpersistent_rope_cache", self.nonpersistent)])
    def state_dict(self):
        return dict(self.named_parameters())

class Runtime(inherited.ActualModel):
    def __init__(self):
        super().__init__(Model(), np, fake_torch, float("inf"))
        self.raise_after_install = self.corrupt_nonwritable = self.change_hidden = False
        self.contexts = []
    def observation(self, contexts):
        values = np.asarray(contexts, dtype=np.int64)
        if values.ndim == 1:
            values = values[None, :]
        self.contexts.extend(row.copy() for row in values)
        self.counter["backbone_calls"] += 1
        self.counter["head_calls"] += 1
        self.counter["prompts"] += len(values)
        self.counter["input_tokens"] += int(values.size)
        candidate = bool(np.any(self.model.embed_out.weight.value))
        if candidate and self.raise_after_install:
            self.model.backbone.value[:] += 1
            self.model.nonpersistent.value[:] += 1
            raise RuntimeError("injected candidate failure after named state mutation")
        rows = []
        for row in values:
            h = ([0., 0.] if row[0] == 0 else [.5, .5] if row[0] == 3
                 else [1., 0.] if len(row) == 2 else [0., 1.])
            rows.append(h)
        hidden = np.asarray(rows, dtype=np.float32)
        if candidate and self.change_hidden:
            hidden += np.float32(.125)
        if candidate and self.corrupt_nonwritable:
            self.model.embed_out.weight.value[3, 0] += np.float32(1.)
        return hidden, (hidden @ self.model.embed_out.weight.value.T).astype(np.float32)

def fixture():
    runtime = Runtime()
    inputs = {"prompt": np.array([2, 3], dtype=np.int64), "target": np.array([1, 0], dtype=np.int64),
              "protection_contexts": np.array([[0, 3]], dtype=np.int64), "protection_labels": np.array([0], dtype=np.int64),
              "holdout_contexts": np.array([[3, 2], [3, 2]], dtype=np.int64), "holdout_labels": np.array([0, 3], dtype=np.int64)}
    margin = {"hidden": np.eye(2), "protection_hidden": np.zeros((1, 2))}
    update = np.array([[0., 9.], [9., 0.]])
    writable = np.array([0, 1], dtype=np.int64)
    item = {"id": "case_01", "prompt_key": "prompt", "target_key": "target"}
    protocol = {"rho": .95, "eos_token": 0,
                "protection": {"rows": 1, "max_logit_drift": 1e-5, "max_abs_nll_change": 2e-5, "top1_changes": 0},
                "resource_limit": {"new_output_bytes": 32 * 1024 * 1024}}
    return runtime, inputs, margin, update, writable, item, protocol

class RunnerChecks(unittest.TestCase):
    def test_strict_probability_has_no_tolerance(self):
        for logp, expected in [(math.log(.95), True), (np.nextafter(math.log(.95), -math.inf), False),
                               (math.log(.95) - 1e-7, False)]:
            lp = np.array([[logp, math.log1p(-math.exp(logp))]])
            measured = helpers.path_metrics(np.zeros((1, 2)), np.array([0]), .95, lambda values: lp)
            self.assertIs(measured["strict_path_floor_passed"], expected)
            self.assertEqual(measured["strict_path_floor_passed"],
                             measured["strict_log_path_floor"] and measured["strict_probability_path_floor"])

    def test_snapshot_restores_nonpersistent_buffers_and_all_parameters(self):
        runtime, *_ = fixture()
        original, snapshot = runtime.state_digest(), helpers.snapshot_all(runtime.model)
        self.assertNotIn("nonpersistent_rope_cache", runtime.model.state_dict())
        for value in [runtime.model.embed_out.weight, runtime.model.backbone, runtime.model.nonpersistent]:
            value.value[:] += 19
        self.assertTrue(helpers.restore_all(runtime, snapshot, original))
        self.assertEqual(runtime.state_digest(), original)
        self.assertTrue(helpers.restore_all(runtime, snapshot, original))

    def test_full_head_words_include_nonwritable_and_signed_zero(self):
        runtime, *_ = fixture()
        expected = runtime.model.embed_out.weight.value.copy()
        runtime.model.embed_out.weight.value[3, 1] = np.float32(-0.)
        with self.assertRaisesRegex(ValueError, "complete head word"):
            helpers.verify_head_words(runtime, expected)

    def test_installation_is_registered_two_rounding_steps(self):
        parent, writable = np.ones((4, 2), dtype=np.float32), np.array([0, 2])
        update = np.array([[2**-24, 2**-23], [-2**-25, 1.]])
        rows, installed, expected = helpers.installation_arrays(parent, writable, update)
        np.testing.assert_array_equal(installed.view(np.uint32), (rows.astype(np.float64) + update.T).astype(np.float32).view(np.uint32))
        np.testing.assert_array_equal(expected[[1, 3]].view(np.uint32), parent[[1, 3]].view(np.uint32))

    def test_failed_stage_keeps_forward_counts_and_prevents_replay(self):
        runtime, *_ = fixture()
        phases = {}
        def fail():
            runtime.counter["backbone_calls"] += 1
            raise RuntimeError("deliberate")
        with self.assertRaises(RuntimeError):
            helpers.stage_call(runtime, phases, "failed", fail)
        self.assertFalse(phases["failed"]["completed"])
        self.assertEqual(phases["failed"]["model_counts"]["backbone_calls"], 1)
        with self.assertRaises(ValueError):
            helpers.stage_call(runtime, phases, "failed", lambda: None)

    def test_greedy_appends_actual_argmax_and_stops_first_mismatch(self):
        runtime, inputs, *_ = fixture()
        runtime.model.embed_out.weight.value[2, 0] = 20.
        result = runtime.greedy(inputs["prompt"], inputs["target"], 0)
        self.assertEqual(result["generated_tokens"], [2])
        self.assertFalse(result["exact_sequence_including_eos"])
        self.assertEqual(runtime.counter["backbone_calls"], 1)
        self.assertEqual(len(runtime.contexts), 1)

    def arm(self, mutation=None):
        runtime, inputs, margin, update, writable, item, protocol = fixture()
        if mutation:
            setattr(runtime, mutation, True)
        head, original = runtime.model.embed_out.weight.value.copy(), runtime.state_digest()
        results = {"phases": {}, "arm": {}}
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        arguments = (runtime, head, update, (inputs, margin, writable, item, helpers.snapshot_all(runtime.model), original),
                     (np, helpers, inherited, inherited), protocol, Path(temporary.name), results, lambda stage: None)
        return runtime, original, results, arguments

    def test_arm_success_counts_and_observation_is_not_selection(self):
        runtime, original, results, arguments = self.arm()
        runner.run_actual_arm(*arguments)
        arm = results["arm"]
        self.assertTrue(arm["strict_joint_actual_gates_passed"])
        self.assertTrue(arm["parent_restored"])
        self.assertFalse(arm["observation"]["used_for_selection"])
        self.assertIsNone(arm["observation"]["acceptance_threshold"])
        self.assertGreater(arm["observation"]["mean_nll_change"], 0.)
        self.assertEqual(runtime.state_digest(), original)
        self.assertEqual(runtime.counter, {"backbone_calls": 10, "head_calls": 10, "prompts": 12, "input_tokens": 27})
        self.assertEqual(sum(x.get("model_counts", {}).get("backbone_calls", 0) for x in results["phases"].values()), 10)

    def test_candidate_exception_restores_mutated_nonpersistent_state(self):
        runtime, original, results, arguments = self.arm("raise_after_install")
        with self.assertRaisesRegex(RuntimeError, "injected candidate"):
            runner.run_actual_arm(*arguments)
        self.assertTrue(results["arm"]["parent_restored"])
        self.assertEqual(runtime.state_digest(), original)
        self.assertIn("injected candidate", results["arm"]["evaluation_error"])

    def test_fresh_teacher_feature_mismatch_is_failure_not_refit(self):
        runtime, original, results, arguments = self.arm("change_hidden")
        with self.assertRaisesRegex(ValueError, "features differ"):
            runner.run_actual_arm(*arguments)
        self.assertTrue(results["arm"]["parent_restored"])
        self.assertEqual(runtime.state_digest(), original)

    def test_nonwritable_head_corruption_is_detected_and_restored(self):
        runtime, original, results, arguments = self.arm("corrupt_nonwritable")
        with self.assertRaisesRegex(ValueError, "complete head word"):
            runner.run_actual_arm(*arguments)
        self.assertTrue(results["arm"]["parent_restored"])
        self.assertEqual(runtime.state_digest(), original)

    def test_wrapper_terminates_its_owned_timed_out_child(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            record = wrapper.supervise([sys.executable, "-c", "import time; time.sleep(30)"],
                os.environ.copy(), root / "stdout", root / "stderr", [], root / "output",
                {"whole_process_seconds": .15, "shutdown_grace_seconds": .05, "new_output_bytes": 100000},
                lambda pid: None)
            self.assertTrue(record["timed_out"])
            self.assertLess(record["returncode"], 0)
            self.assertLess(record["wall_seconds"], 3.)

    def test_nonfinite_rejection_diagnostics_are_preserved(self):
        value = runner.json_safe({"x": np.array([1., np.inf, np.nan])})
        self.assertEqual(value["x"][1], {"nonfinite_float": "inf"})
        self.assertEqual(value["x"][2], {"nonfinite_float": "nan"})
        json.dumps(value, allow_nan=False)

    def mock_rejection_main(self, solver_accept, fail_design=False, primal_feasible=False, cached_drift=False):
        from unittest import mock
        import scipy
        runtime, inputs, margin, update, writable, item, small_protocol = fixture()
        protocol = json.loads((ROOT / "PROTOCOL.json").read_text())
        protocol["cases"] = [item]
        protocol.update(hidden_width=2, vocabulary=4, protection=small_protocol["protection"])
        original_state = runtime.state_digest()
        if cached_drift:
            margin["hidden"] = margin["hidden"] + .5
            margin["protection_hidden"] = margin["protection_hidden"] + .25
        protocol["runtime"].update(numpy=np.__version__, scipy=scipy.__version__, torch="mock", transformers="mock")
        solver_calls = []
        def synthetic_solver(*args, **kwargs):
            np.testing.assert_array_equal(args[0], np.eye(2))
            np.testing.assert_array_equal(kwargs["protection"], np.zeros((1, 2)))
            solver_calls.append(True)
            return (update if solver_accept else None, {"accepted": solver_accept, "status": "mock_decision",
                    "counts": {"network_forward_calls": 0, "network_backprop_calls": 0}})
        fake_floor = types.SimpleNamespace(solve_probability_floor=synthetic_solver)
        torch_module = types.ModuleType("torch")
        torch_module.__version__ = "mock"
        torch_module.float32 = np.float32
        torch_module.set_num_threads = lambda value: None
        torch_module.set_num_interop_threads = lambda value: None
        torch_module.use_deterministic_algorithms = lambda value: None
        torch_module.get_num_threads = lambda: 2
        torch_module.get_num_interop_threads = lambda: 1
        torch_module.get_default_dtype = lambda: np.float32
        torch_module.get_float32_matmul_precision = lambda: "highest"
        torch_module.are_deterministic_algorithms_enabled = lambda: True
        torch_module.backends = types.SimpleNamespace(mkldnn=types.SimpleNamespace(enabled=True))
        transformers_module = types.ModuleType("transformers")
        transformers_module.__version__ = "mock"
        transformers_module.GPTNeoXForCausalLM = types.SimpleNamespace(from_pretrained=lambda *a, **k: runtime.model)
        pools = types.ModuleType("threadpoolctl")
        pools.threadpool_limits = lambda **kwargs: types.SimpleNamespace(restore_original_limits=lambda: None)
        pools.threadpool_info = lambda: []
        mapping = {"runner_helpers.py": helpers, "../probability_resume_v2/run_model_experiment.py": inherited,
                   "../probability_resume_v2/bounded_metrics.py": inherited,
                   "../probability_resume_v2/probability_boundary.py": object(),
                   "../path_probability_floor/v2/newton_cg_refinement.py": types.SimpleNamespace(),
                   "../path_probability_floor/v2/path_probability_floor.py": fake_floor}
        with tempfile.TemporaryDirectory() as directory, contextlib.ExitStack() as stack:
            output = Path(directory) / "result"
            stack.enter_context(mock.patch.object(runner, "preflight", return_value=(protocol, {}, "f" * 64)))
            # Supply both source candidate rows for the unmodified parent-identity check.
            margin["parent_rows"] = np.zeros((2, 2), dtype=np.float32)
            archive = {"update": np.zeros_like(update), **margin}
            stack.enter_context(mock.patch.object(runner, "read_registered_inputs",
                return_value=(inputs, margin, archive, writable,
                              {"npz_archives_read": 0, "inherited_parent_state_sha256": runtime.state_digest()})))
            stack.enter_context(mock.patch.object(runner, "read_parent_head", return_value=np.zeros((4, 2), dtype=np.float32)))
            stack.enter_context(mock.patch.object(runner.registration, "load_bound_module",
                side_effect=lambda name, source, relative, freeze: mapping[relative]))
            stack.enter_context(mock.patch.object(helpers, "same_problem_exact_q",
                return_value=(np.zeros_like(update), np.zeros((2, 2)), {"synthetic_reference": True})))
            stack.enter_context(mock.patch.object(helpers, "assess_design_update",
                return_value={"strict_probability_and_numerical_protection_feasible": primal_feasible}))
            stack.enter_context(mock.patch.object(helpers, "final_integrity", return_value=True))
            stack.enter_context(mock.patch.object(runner.importlib.metadata, "version", return_value="mock"))
            stack.enter_context(mock.patch.dict(sys.modules, {"threadpoolctl": pools,
                "torch": torch_module, "transformers": transformers_module}))
            stack.enter_context(mock.patch.object(inherited, "ActualModel", return_value=runtime))
            if fail_design:
                def failing_teacher(*args):
                    runtime.counter["backbone_calls"] += 1
                    runtime.counter["head_calls"] += 1
                    runtime.model.backbone.value[:] += 1
                    runtime.model.nonpersistent.value[:] += 1
                    raise RuntimeError("injected fresh design failure after state mutation")
                stack.enter_context(mock.patch.object(runtime, "teacher", side_effect=failing_teacher))
            stack.enter_context(mock.patch.object(sys, "argv", ["run_model_experiment.py", "--model", directory,
                "--output", str(output), "--case-id", "case_01", "--source-commit", "a" * 40]))
            code = runner.main()
            result = json.loads((output / "RESULTS.json").read_text())
            success = bool(solver_accept and primal_feasible and not fail_design)
            self.assertIs(result["scientific_success"], success)
            self.assertIs(result["arm"]["installation_started"], success)
            self.assertTrue(result["final_parent_restored"])
            self.assertTrue(result["arm"]["parent_restored"])
            self.assertEqual(runtime.state_digest(), original_state)
            self.assertGreater(result["model_counts"]["backbone_calls"], 0)
            expected_complete = not fail_design and (not solver_accept or primal_feasible)
            self.assertIs(result["complete"], expected_complete)
            self.assertEqual(code, 0 if expected_complete else 1)
            self.assertEqual(len(solver_calls), 0 if fail_design else 1)
            if not fail_design:
                self.assertTrue((output / "FLOOR_SOLVER.json").is_file())
                with np.load(output / "FRESH_DESIGN_FEATURES.npz", allow_pickle=False) as archive:
                    np.testing.assert_array_equal(archive["hidden"], np.eye(2))
                    np.testing.assert_array_equal(archive["protection_hidden"], np.zeros((1, 2)))
            else:
                self.assertFalse((output / "FLOOR_SOLVER.json").exists())
            if not success:
                self.assertTrue(all(row.tolist() != [3, 2] for row in runtime.contexts))
                self.assertNotIn("candidate_teacher", result["phases"])
                self.assertNotIn("parent_observation", result["phases"])
            return result

    def test_solver_rejection_restores_loaded_parent_and_keeps_numerical_report(self):
        result = self.mock_rejection_main(False)
        self.assertIn("frozen_floor_solver_rejected", result["arm"]["rejection"])

    def test_independent_floor_contradiction_never_installs_model(self):
        result = self.mock_rejection_main(True)
        self.assertIn("independent_original_coordinate", result["arm"]["rejection"])

    def test_fresh_design_exception_restores_all_named_state(self):
        result = self.mock_rejection_main(False, fail_design=True)
        self.assertIn("injected fresh design failure", result["error"])
        self.assertFalse(result["phases"]["design_parent_teacher"]["completed"])
        self.assertTrue(result["final_parent_restored"])
        self.assertEqual(result["arm"]["restoration_scope"], "outer_finally_without_candidate_installation")

    def test_fresh_design_full_path_ignores_different_cached_features(self):
        result = self.mock_rejection_main(True, primal_feasible=True, cached_drift=True)
        self.assertTrue(result["scientific_success"])
        difference = result["archived_design_to_current_parent_features"]
        self.assertEqual(difference["teacher_max_abs_difference"], .5)
        self.assertEqual(difference["protection_max_abs_difference"], .25)
        self.assertFalse(difference["archived_features_used_for_fitting"])
        self.assertTrue(result["arm"]["design_to_fresh_parent_features"]["teacher_exact_equal"])
        self.assertTrue(result["arm"]["design_to_fresh_parent_features"]["protection_exact_equal"])
        self.assertFalse(result["arm"]["observation"]["used_for_fit"])
        self.assertFalse(result["arm"]["observation"]["used_for_selection"])
        names = list(result["phases"])
        self.assertLess(names.index("model_loading_and_complete_state_seals"), names.index("design_parent_teacher"))
        self.assertLess(names.index("design_parent_protection"), names.index("floor_solve_and_inner_evaluations"))
        self.assertLess(names.index("floor_solve_and_inner_evaluations"), names.index("parent_observation"))
        self.assertEqual(result["model_counts"]["backbone_calls"], 13)

    def test_design_target_drift_rejected_before_installation(self):
        runtime, original, result, arguments = self.arm()
        arguments[3][1]["hidden"][0, 0] += 1.
        with self.assertRaisesRegex(ValueError, "fresh design features differ"):
            runner.run_actual_arm(*arguments)
        self.assertFalse(result["arm"].get("installation_started", False))
        self.assertTrue(result["arm"]["parent_restored"])
        self.assertEqual(runtime.state_digest(), original)

    def test_design_protection_drift_rejected_before_installation(self):
        runtime, original, result, arguments = self.arm()
        arguments[3][1]["protection_hidden"][0, 0] += 1.
        with self.assertRaisesRegex(ValueError, "fresh design features differ"):
            runner.run_actual_arm(*arguments)
        self.assertFalse(result["arm"].get("installation_started", False))
        self.assertTrue(result["arm"]["parent_restored"])
        self.assertEqual(runtime.state_digest(), original)

    def test_F16_checkpoint_storage_promotes_exactly_to_registered_parent_F32(self):
        import struct
        import torch
        # Real pinned checkpoint header, read without tensor evaluation:
        # sha256 116a02532db461f91386a5b20f942ff2c8d4de7341e21b55caafc3d7b25f49a1
        # embed_out.weight: F16, shape [50304, 128], data_offsets [0, 12877824].
        # Exercise that storage format on small synthetic values, not model rows.
        for dtype, storage in [(np.float16, "F16"), (np.float32, "F32")]:
            values = np.array([[1., -0.], [2**-14, 65504.], [-65504., .333251953125]], dtype=dtype)
            header = json.dumps({"embed_out.weight": {"dtype": storage, "shape": [3, 2],
                                "data_offsets": [0, values.nbytes]}}).encode()
            header += b" " * ((-len(header)) % 8)
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "model.safetensors"
                path.write_bytes(struct.pack("<Q", len(header)) + header + values.tobytes())
                details = {}
                actual = runner.read_parent_head(Path(directory), {"vocabulary": 3, "hidden_width": 2}, np, details)
                expected = torch.from_numpy(values.copy()).to(dtype=torch.float32).numpy()
                np.testing.assert_array_equal(actual.view(np.uint32), expected.view(np.uint32))
                self.assertEqual(details["checkpoint_head_storage_dtype"], storage)
                self.assertEqual(details["checkpoint_head_bytes_read"], values.nbytes)
                self.assertEqual(details["F32_parent_head_bytes"], actual.nbytes)

if __name__ == "__main__":
    unittest.main(verbosity=2)
