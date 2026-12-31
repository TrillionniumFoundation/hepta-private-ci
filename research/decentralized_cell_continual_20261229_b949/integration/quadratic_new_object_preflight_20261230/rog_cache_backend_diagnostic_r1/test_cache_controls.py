"""Zero-model controls for the newly defined diagnostic orchestration only.

All float words below are deterministic miniature arithmetic fixtures. There is
no Torch/NumPy import, checkpoint read, corpus access or model forward.
"""
import ast
import copy
import hashlib
import json
from pathlib import Path
import struct
import tempfile
import time
import types
import unittest
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cache_contract as fixed
from cache_compare import TRACE_SITES, float_difference, ordered_float_word, pair_digest, retained_raw
from cache_coordinator import inventory, known_counts, working_files
from cache_trace import TraceCapture
from rog_runtime_common import canonical


def runtime(arm, capability):
    return {
        "arm": arm, "model_forward_calls": 0, "fit_calls": 0, "torch_threads": 2,
        "torch_interop_threads": 1, "affinity": [0, 1], "torch_default_dtype": "torch.float32",
        "deterministic": True, "grad_enabled": False, "blas_pools": [{"num_threads": 2}],
        "override": None if arm == "A" else "default", "capability": capability,
        "torch_config": "PyTorch built with:\n  - fixed compiler\n  - CPU capability usage: " + capability + "\n  - fixed build settings\n",
        **{key: "fixed-fixture" for key in ("python", "torch", "numpy", "torch_git",
           "python_executable", "platform", "processor")}}


def completed_a():
    return {"status": "CAPTURE_COMPLETE", "arm": "A", "forward_attempts": 100,
            "forward_completed": 100, "cache": {"cache_sha256": fixed.R3_CACHE},
            "raw_cache_sha256": fixed.R3_CACHE,
            "frozen_state_before": {"sha": "fixed"}, "frozen_state_after": {"sha": "fixed"}}


def raw_pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


class Controls(unittest.TestCase):
    def test_all_frozen_python_sources_compile_without_importing_science(self):
        root = Path(__file__).parent
        for name in sorted(fixed.SOURCE_NAMES):
            if name.endswith(".py"):
                source = (root / name).read_text()
                compile(source, str(root / name), "exec")
        import sys
        self.assertNotIn("torch", sys.modules)
        self.assertNotIn("numpy", sys.modules)

    def test_only_requested_environment_delta_is_dispatch(self):
        a, b = fixed.environment("A"), fixed.environment("B")
        self.assertNotIn("ATEN_CPU_CAPABILITY", a)
        self.assertEqual(b.pop("ATEN_CPU_CAPABILITY"), "default")
        self.assertEqual(a, b)

    def test_capability_must_be_supported_and_distinct(self):
        a, b = runtime("A", "AVX512"), runtime("B", "DEFAULT")
        fixed.check_capabilities(a, b)
        for aa, bb in ((runtime("A", "DEFAULT"), b), (a, runtime("B", "AVX512")),
                       (a, runtime("B", "unknown"))):
            with self.assertRaises(ValueError):
                fixed.check_capabilities(aa, bb)

    def test_thread_input_and_zero_model_capability_fields_are_binding(self):
        a, b = runtime("A", "AVX512"), runtime("B", "DEFAULT")
        mutations = {"torch_threads": 1, "affinity": [0], "model_forward_calls": 1,
                     "python": "different", "override": None, "blas_pools": []}
        for field, value in mutations.items():
            changed = copy.deepcopy(b)
            changed[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                fixed.check_capabilities(a, changed)

    def test_a_mismatch_prevents_b(self):
        good = completed_a()
        fixed.permit_b(good)
        for field, value in (("status", "FAILED_OR_UNKNOWN"), ("forward_attempts", 99),
                             ("forward_completed", 99), ("raw_cache_sha256", fixed.OLD_CACHE),
                             ("frozen_state_after", {"sha": "changed"})):
            bad = copy.deepcopy(good)
            bad[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                fixed.permit_b(bad)
        bad = copy.deepcopy(good)
        bad["cache"]["cache_sha256"] = fixed.OLD_CACHE
        with self.assertRaises(ValueError):
            fixed.permit_b(bad)

    def test_peer_source_parameter_and_scalar_bindings(self):
        a = {key: {"value": 1} for key in ("windows", "frozen_state_before", "frozen_state_after",
             "scalar_hex", "model_parameters", "raw_schema", "input_files")}
        fixed.peer_identity(a, copy.deepcopy(a))
        for key in a:
            b = copy.deepcopy(a)
            b[key] = {"value": 2}
            with self.subTest(field=key), self.assertRaises(ValueError):
                fixed.peer_identity(a, b)

    def test_pair_digest_matches_independent_literal_header_oracle(self):
        h = struct.pack("<f", 0.25) * (512 * 32)
        y = struct.pack("<q", 7) * 512
        oracle = hashlib.sha256(b'["float32",[512,32]]' + h + b'["int64",[512]]' + y).hexdigest()
        self.assertEqual(pair_digest(h, y), oracle)
        with self.assertRaises(ValueError):
            pair_digest(h[:-1], y)

    def test_exact_words_signed_zero_and_adjacent_negative_ulp(self):
        a = struct.pack("<III", 0x00000000, 0xbf800000, 0x3f800000)
        b = struct.pack("<III", 0x80000000, 0xbf800001, 0x3f800001)
        result = float_difference(a, b)
        self.assertEqual(result["changed_words"], 3)
        self.assertEqual(result["signed_zero_only_changes"], 1)
        self.assertEqual(result["maximum_ordered_word_ulp"], 1)
        self.assertEqual(result["first"]["flat_index"], 0)
        self.assertEqual(result["first"]["absolute_difference"], 0.0)
        self.assertEqual(ordered_float_word(0x80000000) + 1, ordered_float_word(0))

    def test_nonfinite_and_malformed_raw_bytes_fail(self):
        for word in (0x7f800000, 0xff800000, 0x7fc00000):
            raw = struct.pack("<I", word)
            with self.assertRaises(ValueError):
                float_difference(raw, raw)
        with self.assertRaises(ValueError):
            float_difference(b"\0", b"\0")
        with self.assertRaises(ValueError):
            float_difference(b"\0" * 4, b"\0" * 8)

    def test_retained_raw_full_chain_and_one_byte_mutation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            hidden = struct.pack("<f", 0.25) * (512 * 32)
            labels = struct.pack("<q", 7) * 512
            batch = {"pair_sha256": pair_digest(hidden, labels),
                     "hidden_sha256": hashlib.sha256(hidden).hexdigest(),
                     "labels_sha256": hashlib.sha256(labels).hexdigest()}
            raw_files = {"hidden-000.f32": hidden * 50, "hidden-001.f32": hidden * 50,
                         "labels.i64": labels * 100}
            for name, raw in raw_files.items():
                (root / name).write_bytes(raw)
            chain = hashlib.sha256(bytes.fromhex(batch["pair_sha256"]) * 100).hexdigest()
            report = {"raw_files": {name: raw_pin(raw) for name, raw in raw_files.items()},
                      "batches": [dict(batch, batch_index=i) for i in range(100)],
                      "cache": {"cache_sha256": chain}, "raw_cache_sha256": chain}
            self.assertEqual(len(retained_raw(root, report)), 100)
            altered = bytearray(raw_files["hidden-000.f32"])
            altered[123] ^= 1
            (root / "hidden-000.f32").write_bytes(altered)
            report["raw_files"]["hidden-000.f32"] = raw_pin(altered)
            with self.assertRaises(ValueError):
                retained_raw(root, report)

    def test_trace_hook_returns_none_and_only_copies_observation(self):
        raw = struct.pack("<f", 0.25) * (8 * 64 * 32)
        array = types.SimpleNamespace(dtype="float32", shape=(8, 64, 32),
                                      tobytes=lambda order: raw)
        class Observation:
            dtype = "torch.float32"
            shape = (8, 64, 32)
            device = types.SimpleNamespace(type="cpu")
            def detach(self): return self
            def cpu(self): return self
            def contiguous(self): return self
            def numpy(self): return array
        with tempfile.TemporaryDirectory() as directory:
            trace = TraceCapture.__new__(TraceCapture)
            trace.root = Path(directory)
            trace.started_ns = time.monotonic_ns()
            trace.attempts, trace.completed = 1, 0
            trace.current, trace.handles, trace.streams = [], [], {}
            trace.np = types.SimpleNamespace(isfinite=lambda _: types.SimpleNamespace(all=lambda: True))
            observation = Observation()
            self.assertIsNone(trace.observe("embedding.output", observation))
            self.assertEqual(raw, (trace.root / "trace-first.f32").read_bytes())
            self.assertEqual(trace.current[0]["sha256"], hashlib.sha256(raw).hexdigest())
            self.assertEqual(observation.numpy().tobytes(order="C"), raw)
            trace.close()
        self.assertEqual(len(TRACE_SITES), 15)

    def test_missing_capture_receipt_is_unknown_not_zero(self):
        with tempfile.TemporaryDirectory() as directory:
            result = known_counts(Path(directory), {"capture_stage_intents": ["A"]})
            self.assertFalse(result["counts_complete"])
            self.assertIsNone(result["forward_attempts"])
            self.assertIsNone(result["forward_completed"])
            empty = known_counts(Path(directory), {"capture_stage_intents": []})
            self.assertEqual(empty["forward_attempts"], 0)

    def test_archive_namespace_rejects_unexpected_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "FINAL.json").write_bytes(canonical({"accepted": False}))
            self.assertEqual(inventory(root)["file_count"], 1)
            (root / "unexpected.bin").write_bytes(b"outside the frozen roster")
            with self.assertRaises(ValueError):
                inventory(root)


    def test_working_tree_checks_actual_file_bound(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "small.bin").write_bytes(b"bound")
            self.assertEqual(working_files(root)["bytes"], 5)
            with (root / "too-large.bin").open("xb") as stream:
                stream.truncate((4 << 20) + 1)
            with self.assertRaises(ValueError):
                working_files(root)


    def test_dynamic_configuration_line_is_bound_and_raw_text_retained(self):
        a, b = runtime("A", "AVX512"), runtime("B", "DEFAULT")
        original_a, original_b = a["torch_config"], b["torch_config"]
        self.assertNotEqual(original_a, original_b)
        fixed.check_capabilities(a, b)
        self.assertEqual(a["torch_config"], original_a)
        self.assertEqual(b["torch_config"], original_b)
        changed = copy.deepcopy(b)
        changed["torch_config"] = changed["torch_config"].replace("fixed compiler", "different compiler")
        with self.assertRaises(ValueError):
            fixed.check_capabilities(a, changed)

    def test_configuration_missing_duplicate_or_wrong_capability_is_rejected(self):
        a, b = runtime("A", "AVX512"), runtime("B", "DEFAULT")
        for raw in (
            "PyTorch built with:\n  - fixed compiler\n",
            b["torch_config"] + "  - CPU capability usage: DEFAULT\n",
            b["torch_config"].replace("usage: DEFAULT", "usage: AVX512")):
            changed = copy.deepcopy(b)
            changed["torch_config"] = raw
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                fixed.check_capabilities(a, changed)


if __name__ == "__main__":
    unittest.main(verbosity=2)
