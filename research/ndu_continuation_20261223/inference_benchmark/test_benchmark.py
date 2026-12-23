"""Synthetic semantic gates; never evaluates the official confirmation rows."""
import copy
import hashlib
import importlib.util
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

import numpy as np

import benchmark
import prepared
import records

ROOT = Path(__file__).resolve().parent


def make_policy(root=(0.0, 0.0), after_t=0.0, after_i=0.0, margin=0.0):
    policy = dict(width=100, margin=margin)
    for name, bias in (("root", root), ("after_t", (after_t,)), ("after_i", (after_i,))):
        outputs = len(bias)
        policy[name] = dict(weight=np.zeros((10, 100, outputs)).tolist(),
                            bias=np.tile(bias, (10, 1)).tolist())
    return policy


class SyntheticSemantics(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="ndu-benchmark-test-")
        cls.directory = Path(cls.temp.name)
        # Only frozen source is read from this archive, never inputs or outcomes.
        with zipfile.ZipFile(ROOT.parent/"evidence/confirmation/confirmation_results.zip") as archive:
            source = archive.read("source/numpy_model.py")
        if hashlib.sha256(source).hexdigest() != benchmark.MODEL_SHA:
            raise AssertionError("Reference model differs")
        source_path = cls.directory/"numpy_model.py"
        source_path.write_bytes(source)
        spec = importlib.util.spec_from_file_location("synthetic_frozen_model", source_path)
        cls.model = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.model)
        rng = np.random.default_rng(2846301)
        cls.weights = {}
        for name, shape in cls.model._LAYER_SHAPES.items():
            cls.weights[name+".weight"] = (rng.normal(size=shape)*0.04).astype(np.float32)
            cls.weights[name+".bias"] = (rng.normal(size=shape[0])*0.02).astype(np.float32)
        cls.x = rng.normal(size=(12, 128)).astype(np.float32)
        protocol = json.loads((ROOT/"PROTOCOL.json").read_text())
        cls.gate = prepared.FastNativeGate(ROOT.parent/"hia_gate", protocol["inputs"]["hia_file_sha256"])

    @classmethod
    def tearDownClass(cls):
        cls.gate.close()
        cls.temp.cleanup()

    def run_arms(self, policy, row=0):
        immutable = prepared.prepare_policy(policy)
        callables = benchmark.functions_for(self.model, self.weights, policy, immutable, self.gate)
        return [benchmark.timed_call(function, self.x[row], 1103, row, arm)[0]
                for arm, function in enumerate(callables)], immutable

    def assert_same(self, records_to_check):
        identity = records.canonical_digest(records_to_check[0])
        for record in records_to_check[1:]:
            self.assertEqual(records.canonical_digest(record), identity)
            flags, errors = records.difference(record, records_to_check[0])
            self.assertFalse(flags.any())
            self.assertTrue(np.array_equal(errors, [0.0, 0.0]))

    def test_all_five_routes_and_strict_ties(self):
        cases = [(make_policy((-0.25, -0.125)), ""),
                 (make_policy((0.25, 0.125)), "T"),
                 (make_policy((0.25, 0.125), after_t=0.25), "TI"),
                 (make_policy((0.125, 0.25)), "I"),
                 (make_policy((0.125, 0.25), after_i=0.25), "IT"),
                 (make_policy((0.25, 0.25)), "T"),
                 (make_policy((0.125, 0.125), margin=0.125), ""),
                 (make_policy((0.25, 0.125), after_t=0.125, margin=0.125), "T")]
        for policy, expected in cases:
            for row in range(len(self.x)):
                with self.subTest(route=expected, row=row):
                    outputs, immutable = self.run_arms(policy, row)
                    self.assert_same(outputs[:4])
                    self.assertEqual(outputs[0]["route"], expected)
                    audit = self.gate.audit(outputs[3], immutable)
                    self.assertEqual(audit["integer_mismatches"], 0)
                    self.assertLessEqual(audit["max_quantization_error"], 2**-25)
                    self.assertEqual(outputs[4]["route"], "T")

    def test_nonzero_token_indexed_banks_preserve_bits(self):
        rng = np.random.default_rng(90041)
        policy = make_policy()
        for name in ("root", "after_t", "after_i"):
            for key in ("weight", "bias"):
                shape = np.asarray(policy[name][key]).shape
                policy[name][key] = (rng.normal(size=shape)*0.07).tolist()
        before = json.dumps(policy, sort_keys=True)
        for row in range(len(self.x)):
            outputs, _ = self.run_arms(policy, row)
            self.assert_same(outputs[:3])
        self.assertEqual(before, json.dumps(policy, sort_keys=True))

    def test_immutable_banks_and_validation(self):
        raw = make_policy((0.25, -0.125))
        policy = prepared.prepare_policy(raw)
        with self.assertRaises(TypeError):
            policy["width"] = 90
        for name in ("root", "after_t", "after_i"):
            with self.assertRaises(TypeError):
                policy[name]["bias"] = np.zeros((10, 1))
            for key in ("weight", "bias"):
                value = policy[name][key]
                self.assertEqual(value.dtype, np.float64)
                self.assertEqual(value.tobytes(), np.asarray(raw[name][key], np.float64).tobytes())
                with self.assertRaises(ValueError):
                    value.flat[0] = 1.0
                with self.assertRaises(ValueError):
                    value.setflags(write=True)
        broken = copy.deepcopy(raw)
        broken["root"]["weight"][0][0][0] = float("nan")
        with self.assertRaises(ValueError):
            prepared.prepare_policy(broken)
        broken = copy.deepcopy(raw)
        broken["after_i"]["bias"] = [0.0]
        with self.assertRaises(ValueError):
            prepared.prepare_policy(broken)

    def test_quantization_can_change_action_without_fallback(self):
        cases = [(make_policy((2**-26, -0.25)), "T", ""),
                 (make_policy((0.25, 0.25+2**-26)), "I", "T")]
        for policy, floating_route, native_route in cases:
            outputs, immutable = self.run_arms(policy)
            self.assert_same(outputs[:3])
            self.assertEqual(outputs[0]["route"], floating_route)
            self.assertEqual(outputs[3]["route"], native_route)
            self.assertNotEqual(records.canonical_digest(outputs[0]), records.canonical_digest(outputs[3]))
            self.assertEqual(outputs[0]["trace"][0]["scores"], outputs[3]["trace"][0]["scores"])
            audit = self.gate.audit(outputs[3], immutable)
            self.assertEqual(audit["integer_mismatches"], 0)
            self.assertEqual(audit["quantized_float_action_changes"], 1)
            self.assertLessEqual(audit["max_quantization_error"], 2**-25)

    def test_q24_rejects_nonfinite_and_out_of_range(self):
        for value in (float("nan"), float("inf"), float("-inf"), 129.0, -129.0):
            with self.assertRaises(ValueError):
                self.gate.decide([value, 0.0], 0.0, 12008, 0, 100)
        self.assertEqual(self.gate.adapter.quantize(2**-25), self.gate.adapter.OFFSET)
        self.assertEqual(self.gate.adapter.quantize(3*2**-25), self.gate.adapter.OFFSET+2)

    def test_record_roundtrip_and_difference_detection(self):
        outputs, _ = self.run_arms(make_policy((0.25, 0.125), after_t=0.25))
        arrays = records.allocate((len(outputs),))
        for index, record in enumerate(outputs):
            records.put(arrays, (index,), record)
            self.assert_same([record, records.get(arrays, (index,))])
        changed = copy.deepcopy(outputs[0])
        changed["trace"][0]["scores"][0] = np.nextafter(changed["trace"][0]["scores"][0], np.inf)
        flags, errors = records.difference(changed, outputs[0])
        self.assertTrue(flags[records.DIFFERENCE_FIELDS.index("score_bytes")])
        self.assertTrue(flags[-1])
        self.assertGreater(errors[0], 0.0)
        changed = copy.deepcopy(outputs[0])
        changed["image"][0] = np.nextafter(changed["image"][0], np.float32(np.inf))
        flags, errors = records.difference(changed, outputs[0])
        self.assertTrue(flags[records.DIFFERENCE_FIELDS.index("image_bytes")])
        self.assertGreater(errors[1], 0.0)

    def test_rng_stream_identity_and_timer_relationship(self):
        for arm in range(5):
            seen, elapsed, total = benchmark.timed_call(lambda _, rng: rng.random(8), None, 2207, 17, arm)
            expected = np.random.default_rng(np.random.SeedSequence([2026122303, 2207, 17, int(arm == 4)])).random(8)
            np.testing.assert_array_equal(seen, expected)
            self.assertGreater(elapsed, 0)
            self.assertGreaterEqual(total, elapsed)


if __name__ == "__main__":
    unittest.main(verbosity=2)
