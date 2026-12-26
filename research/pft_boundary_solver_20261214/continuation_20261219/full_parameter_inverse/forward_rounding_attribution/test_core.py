"""Synthetic NumPy/mocked-Torch checks; no real model or historical data used."""

from contextlib import nullcontext
import copy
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
for name, path in (
    ("inverse_math", HERE.parent/"inverse_math.py"),
    ("parameter_identity", HERE.parent/"parameter_identity.py"),
    ("attribution_math", HERE/"attribution_math.py"),
    ("promoted_state", HERE/"promoted_state.py"),
    ("attribution_core", HERE/"attribution_core.py"),
):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)

from inverse_math import array_sha, installation_block
from parameter_identity import FullParameterIdentity
from attribution_math import attribution_vectors, branch_arrays, word_comparison
from promoted_state import PromotedIdentity
from attribution_core import BudgetWriter, collect_forward, forward_totals, run_fixed_pair


class Tensor:
    """Only the CPU copy/word/forward-result interface used by these checks."""
    def __init__(self, data):
        self.data = np.asarray(data)
        self.requires_grad, self.grad = False, None
        self.device = types.SimpleNamespace(type="cpu")
    @property
    def dtype(self):
        return self.data.dtype
    @property
    def shape(self):
        return self.data.shape
    def numel(self):
        return self.data.size
    def untyped_storage(self):
        return types.SimpleNamespace(data_ptr=lambda: self.data.__array_interface__["data"][0])
    def detach(self):
        return self
    def cpu(self):
        return self
    def contiguous(self):
        return self
    def numpy(self):
        return self.data
    def copy_(self, other):
        np.copyto(self.data, other.data, casting="unsafe")
        return self
    def requires_grad_(self, flag):
        self.requires_grad = bool(flag)
        return self
    def to(self, dtype):
        return Tensor(self.data.astype(dtype))
    def all(self):
        return Tensor(self.data.all())
    def item(self):
        return self.data.item()
    def __getitem__(self, index):
        if isinstance(index, tuple):
            index = tuple(i.data if isinstance(i, Tensor) else i for i in index)
        return Tensor(self.data[index])


def fake_torch():
    module = types.ModuleType("torch")
    module.float64, module.float32 = np.dtype("float64"), np.dtype("float32")
    module.is_tensor = lambda value: isinstance(value, Tensor)
    module.from_numpy = lambda value: Tensor(value)
    module.no_grad = nullcontext
    module.inference_mode = nullcontext
    module.isfinite = lambda value: Tensor(np.isfinite(value.data))
    module.arange = np.arange
    def log_softmax(value, dim):
        centered = value.data - value.data.max(axis=dim, keepdims=True)
        return Tensor(centered - np.log(np.exp(centered).sum(axis=dim, keepdims=True)))
    module.log_softmax = log_softmax
    return module


class Model:
    def __init__(self):
        self.training = False
        self.parameters = {
            "weight": Tensor(np.array([1.0, -0.0, -2.0], dtype=np.float32)),
            "bias": Tensor(np.array([0.5, -0.25], dtype=np.float32))}
        self.buffers = {"frequency": Tensor(np.array([0.125, 2.0], dtype=np.float32))}
        # Mirrors a nonregistered original_inv_freq cache: .to does not promote it.
        self.plain_frequency = Tensor(np.array([0.125, 2.0], dtype=np.float32))
        self.call_arguments = []
    def named_parameters(self, remove_duplicate=True):
        return iter(self.parameters.items())
    def named_buffers(self, remove_duplicate=True):
        return iter(self.buffers.items())
    def modules(self):
        return iter([self])
    def named_modules(self):
        return iter([("", self)])
    def to(self, dtype):
        for values in (self.parameters, self.buffers):
            for name, tensor in values.items():
                values[name] = Tensor(tensor.data.astype(dtype))
        return self
    def __call__(self, **kwargs):
        self.call_arguments.append(kwargs)
        dtype = self.parameters["weight"].dtype
        value = sum(float(p.data.sum()) for p in self.parameters.values())
        logits = np.array([[[value, 1., 2., -1., 0.]],
                           [[0., value, -1., 2., 1.]]], dtype=dtype)
        return types.SimpleNamespace(logits=Tensor(logits))


def fixture():
    original = Model()
    identity = FullParameterIdentity(original)
    blocks = {
        "weight": np.array([[2.**-24, 2.**-150, 0.125],
                            [2.**-25, 0., -0.25]], dtype=np.float64),
        "bias": np.array([[0.25, -0.125], [-0.5, 0.25]], dtype=np.float64)}
    coefficients = np.array([1.0, 0.125], dtype=np.float64)
    # Generate the historical installation with the unchanged old installer.
    with identity.install(blocks, coefficients, "synthetic_history") as old:
        historical_sha = old["installed_parameter_buffer_sha256"]
    old = copy.deepcopy(old)
    clone = copy.deepcopy(original).to(np.float64)
    state = PromotedIdentity(clone, identity)
    point = {"label": "synthetic_first", "coefficients": coefficients, "blocks": blocks,
             "expected_installed_parameter_buffer_sha256": historical_sha,
             "installation_details": old}
    return original, identity, clone, state, point


class AttributionChecks(unittest.TestCase):
    def setUp(self):
        self.torch_patch = patch.dict(sys.modules, {"torch": fake_torch()})
        self.torch_patch.start()
    def tearDown(self):
        self.torch_patch.stop()

    def test_original_RN32_words_and_exact_F64_lift_include_ties_and_subnormal(self):
        parent = np.array([1., -1., 0., -0., np.finfo(np.float32).max], np.float32)
        delta = np.array([2.**-24, -2.**-24, 2.**-150, -2.**-150, 0.], np.float64)
        block = np.stack([delta, np.zeros_like(delta)])
        ideal, rounded, lifted, record = branch_arrays(parent, block, np.array([1., 0.]))
        old_words, old_record = installation_block(parent, delta, block)
        self.assertEqual(rounded.tobytes(), old_words.tobytes())
        self.assertEqual(lifted.tobytes(), old_words.astype(np.float64).tobytes())
        self.assertEqual(record["historical_F32_words_sha256"], old_record["installed_words_sha256"])
        self.assertGreater(record["ideal_and_lifted_unequal_words"], 0)
        self.assertEqual(rounded[0], np.float32(1.))
        self.assertEqual(rounded[2], np.float32(0.))
        self.assertTrue(np.signbit(rounded[3]))
        self.assertNotEqual(ideal.tobytes(), lifted.tobytes())

    def test_word_comparison_distinguishes_signed_zero_and_schema(self):
        item = word_comparison(np.array([-0.], np.float64), np.array([0.], np.float64))
        self.assertEqual(item["unequal_storage_words"], 1)
        self.assertFalse(item["exact_word_readback_verified"])
        with self.assertRaisesRegex(ValueError, "schema"):
            word_comparison(np.array([0.], np.float32), np.array([0.], np.float64))

    def test_vector_decompositions_are_signed_not_norm_partitions(self):
        rng = np.random.default_rng(18)
        vectors = [rng.normal(size=2) for _ in range(7)]
        result = attribution_vectors(*vectors)
        self.assertLess(result["identity_roundoff_norms"]["target_residual"], 2e-15)
        self.assertLess(result["identity_roundoff_norms"]["parent_centered"], 2e-15)
        norms = result["norms"]
        parts = (norms["promoted_ideal_target_residual"]
                 + norms["weight_rounding_effect_under_promoted_path"]
                 + norms["historical_F32_minus_promoted_rounded_path"])
        self.assertGreater(parts, norms["historical_F32_target_residual"])
        self.assertFalse(result["pure_Taylor_curvature_claim"])
        vectors[0][0] = np.nan
        with self.assertRaisesRegex(ValueError, "finite"):
            attribution_vectors(*vectors)

    def test_promoted_installations_verify_old_words_and_restore_every_tensor(self):
        original, identity, clone, state, point = fixture()
        old_restore_count = len(identity.restorations)
        observations = {}
        for branch in ("rounded_F32_lifted", "ideal_F64"):
            with state.install(point["blocks"], point["coefficients"], branch, branch,
                               point["expected_installed_parameter_buffer_sha256"],
                               point["installation_details"]) as record:
                observations[branch] = {n: p.data.copy() for n,p in clone.parameters.items()}
                self.assertTrue(identity.check_parent())
                self.assertEqual(record["total_unequal_storage_words"], 0)
                self.assertEqual(clone.buffers["frequency"].dtype, np.dtype("float64"))
                self.assertEqual(clone.plain_frequency.dtype, np.dtype("float32"))
            self.assertTrue(state.check_parent())
            self.assertTrue(record["restoration_verified"])
            self.assertEqual(len(record["restoration"]["full_word_audit"]["parameter"]), 2)
        self.assertNotEqual(observations["rounded_F32_lifted"]["weight"].tobytes(),
                            observations["ideal_F64"]["weight"].tobytes())
        self.assertEqual(len(identity.restorations), old_restore_count)
        self.assertEqual(len(state.restorations), 2)

    def test_exception_restores_clone_words_plain_cache_and_flags_without_original_write(self):
        _, identity, clone, state, point = fixture()
        old_restore_count = len(identity.restorations)
        with self.assertRaisesRegex(RuntimeError, "synthetic forward failure"):
            with state.install(point["blocks"], point["coefficients"], "ideal_F64", "failure",
                               point["expected_installed_parameter_buffer_sha256"],
                               point["installation_details"]):
                clone.buffers["frequency"].data[0] = 99.
                clone.plain_frequency.data[0] = 101.
                clone.training = True
                clone.parameters["weight"].requires_grad_(True)
                clone.parameters["weight"].grad = object()
                raise RuntimeError("synthetic forward failure")
        self.assertTrue(state.check_parent())
        self.assertTrue(identity.check_parent())
        self.assertEqual(len(identity.restorations), old_restore_count)
        self.assertEqual(state.installations[-1]["status"], "failed")
        self.assertTrue(state.installations[-1]["restoration_verified"])

    def test_historical_mismatch_and_shared_plain_storage_are_rejected(self):
        _, identity, _, state, point = fixture()
        bad = copy.deepcopy(point["installation_details"])
        bad["summary"]["per_parameter"][1]["installed_words_sha256"] = "0"*64
        with self.assertRaisesRegex(ValueError, "reconstructed original"):
            with state.install(point["blocks"], point["coefficients"], "ideal_F64", "bad",
                               point["expected_installed_parameter_buffer_sha256"], bad):
                self.fail("inadmissible words reached forward")
        self.assertTrue(state.check_parent())
        bad_clone = copy.deepcopy(identity.model).to(np.float64)
        bad_clone.plain_frequency = identity.model.plain_frequency
        with self.assertRaisesRegex(ValueError, "shares parent"):
            PromotedIdentity(bad_clone, identity)

    def test_create_only_budget_and_exact_output_words(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()/"attribution"
            writer = BudgetWriter(root, 2048)
            with self.assertRaisesRegex(ValueError, "budget"):
                writer.write_bytes("too_big.bin", b"x"*2049)
            self.assertFalse((root/"too_big.bin").exists())
            values = {"log_probs": np.array([-0., -2.], np.float64),
                      "logits": np.array([[0., -0.]], np.float32)}
            receipt = writer.write_arrays("OBSERVATIONS/check.npz", values)
            self.assertTrue(receipt["exact_readback_verified"])
            self.assertEqual(receipt["filename"], "attribution/OBSERVATIONS/check.npz")
            with self.assertRaises(FileExistsError):
                writer.write_arrays("OBSERVATIONS/check.npz", values)
            with self.assertRaises(FileExistsError):
                BudgetWriter(root, 2048)
            with self.assertRaisesRegex(ValueError, "unsafe"):
                writer.write_bytes("../escape.bin", b"x")

    def test_six_fixed_pairs_and_controls_have_14_plus_2_forward_cap(self):
        from attribution_core import observe_and_save
        original, identity, clone, state, point = fixture()
        contexts, labels = np.zeros((2,128), np.int64), np.array([0,1], np.int64)
        protocol = {"vocabulary": 5, "maximum_clone_forward_calls":14,
                    "maximum_original_forward_calls":2,
                    "clone_branches":["rounded_F32_lifted", "ideal_F64"]}
        counts = {"clone_installations_started":0, "clone_installations_completed":0}
        with tempfile.TemporaryDirectory() as temp, patch.object(
                np.linalg, "solve", side_effect=AssertionError("no new solve allowed")):
            writer = BudgetWriter(Path(temp).resolve()/"attribution", 1024**2)
            def observe(stage):
                return observe_and_save(clone,state,contexts,labels,protocol,counts,"clone",stage,writer)
            observe_and_save(original,identity,contexts,labels,protocol,counts,
                             "original_f32","original_parent_before",writer)
            observe("promoted_parent_before")
            for index in range(6):
                outputs, audits = run_fixed_pair({**point,"label":f"fixed_point_{index}"},
                                                 state,protocol,observe,writer,counts)
                self.assertEqual(list(outputs), protocol["clone_branches"])
                self.assertEqual(list(audits), protocol["clone_branches"])
            observe("promoted_parent_after")
            observe_and_save(original,identity,contexts,labels,protocol,counts,
                             "original_f32","original_parent_after",writer)
            totals = forward_totals(counts)
            self.assertEqual(totals["clone"], {"calls_started":14,"calls_completed":14,
                "prompts_started":28,"input_token_visits_started":3584})
            self.assertEqual(totals["original_f32"], {"calls_started":2,"calls_completed":2,
                "prompts_started":4,"input_token_visits_started":512})
            self.assertEqual(counts["clone_installations_started"],12)
            self.assertEqual(counts["clone_installations_completed"],12)
            self.assertEqual(len(state.restorations),12)
            self.assertTrue(identity.check_parent())
            before = len(clone.call_arguments)
            with self.assertRaisesRegex(ValueError,"budget"):
                observe("unregistered_extra_forward")
            self.assertEqual(len(clone.call_arguments),before)
            self.assertNotIn("unregistered_extra_forward",counts["forward_stages"])
            for kwargs in clone.call_arguments:
                self.assertFalse(kwargs["use_cache"])
                self.assertTrue(kwargs["return_dict"])
                self.assertFalse(kwargs["output_hidden_states"])
                self.assertEqual(kwargs["logits_to_keep"],1)

    def test_second_branch_failure_keeps_first_output_and_both_installation_audits(self):
        from attribution_core import observe_and_save
        _, identity, clone, state, point = fixture()
        contexts, labels = np.zeros((2,128),np.int64), np.array([0,1],np.int64)
        protocol = {"vocabulary":5,"maximum_clone_forward_calls":14,
                    "maximum_original_forward_calls":2,
                    "clone_branches":["rounded_F32_lifted","ideal_F64"]}
        counts = {"clone_installations_started":0,"clone_installations_completed":0}
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()/"attribution"
            writer = BudgetWriter(root,1024**2)
            def observe(stage):
                if stage.endswith("ideal_F64"):
                    raise RuntimeError("second branch failed before forward")
                return observe_and_save(clone,state,contexts,labels,protocol,counts,
                                        "clone",stage,writer)
            with self.assertRaisesRegex(RuntimeError,"second branch failed"):
                run_fixed_pair(point,state,protocol,observe,writer,counts)
            self.assertEqual(len(list((root/"OBSERVATIONS").glob("*.npz"))),1)
            audits = list((root/"INSTALLATION_DETAILS").glob("*.json"))
            self.assertEqual(len(audits),2)
            self.assertTrue(all(json.loads(p.read_text())["restoration_verified"] for p in audits))
            self.assertTrue(state.check_parent())
            self.assertTrue(identity.check_parent())
            self.assertEqual(forward_totals(counts)["clone"]["calls_started"],1)
            self.assertEqual(len(state.restorations),2)


if __name__ == "__main__":
    unittest.main(verbosity=2)


