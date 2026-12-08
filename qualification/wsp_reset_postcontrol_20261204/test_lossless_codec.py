"""Boundary regressions using the immutable failed-supervisor fixture."""

import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import time
import types
import unittest

from lossless_codec import make_validator


ROOT = Path(__file__).resolve().parent
SUPERVISOR_SHA256 = "936725a8dda61a9abb728697b98dba21f0a07aecac116aba3118abb7974865eb"
FIXTURE_SHA256 = "19d399291b660f548de214bbff4fd537a1cacd1533deb098d57b777066568430"


def pinned_bytes(name, expected):
    raw = (ROOT / "original" / name).read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise AssertionError("immutable test dependency changed: " + name)
    return raw


def mp(bits, exponent=None):
    if bits == 0:
        return {"mp": [0, "0", 0, 0]}
    integer = (1 << (bits - 1)) | 1
    return {"mp": [0, format(integer, "x"), -bits if exponent is None else exponent, bits]}


def record(value, phase="positive_bin", label=160, bits=535):
    container = "positive_quadrature" if phase == "positive_bin" else "integral"
    return {"phase": phase, "precision_label": label, "precision_bits": bits,
            container: {"reported_error_estimate": value}}


class LosslessCodecTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pinned_bytes("reset_supervisor.py", SUPERVISOR_SHA256)
        spec = importlib.util.spec_from_file_location(
            "immutable_reset_supervisor_codec_test", ROOT / "original" / "reset_supervisor.py")
        cls.legacy = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.legacy)
        cls.fixture = json.loads(pinned_bytes("bin_000_160_00.json", FIXTURE_SHA256))

    def setUp(self):
        self.validate, self.stats = make_validator(self.legacy)
        self.deadline = time.perf_counter() + 30

    def rejected(self, value, **kwargs):
        with self.assertRaises(ValueError):
            self.validate(value, self.deadline, **kwargs)

    def test_actual_555_bit_record_keeps_scientific_gate_and_all_bytes_unchanged(self):
        value = copy.deepcopy(self.fixture)
        before = json.dumps(value, sort_keys=True)
        original_decoder = self.legacy.mp_value
        original_gate = self.legacy.numerical_gate
        self.assertEqual(value["positive_quadrature"]["reported_error_estimate"]["mp"][3], 555)
        with self.assertRaisesRegex(ValueError, "MP tuple scalar format"):
            self.legacy.validate_lossless(value, self.deadline)
        self.validate(value, self.deadline)
        self.assertTrue(self.legacy.numerical_gate(
            value["comparison"], 535, "1e-12", "normalized_max_1", self.deadline))
        self.assertEqual(before, json.dumps(value, sort_keys=True))
        self.assertIs(self.legacy.mp_value, original_decoder)
        self.assertIs(self.legacy.numerical_gate, original_gate)
        self.assertEqual(self.stats["extended_tuple_count"], 1)
        self.assertEqual(self.stats["maximum_extended_bitcount"], 555)
        self.assertEqual(self.stats["diagnostic_tuple_count"], 1)

    def test_only_three_declared_phase_positions_admit_guard_bits(self):
        actual = self.fixture["positive_quadrature"]["reported_error_estimate"]
        for phase in ("positive_bin", "stationary_normalization", "ordered_killed_survival"):
            with self.subTest(phase=phase):
                self.validate(record(copy.deepcopy(actual), phase), self.deadline)
        self.assertEqual(self.stats["extended_tuple_count"], 3)

    def test_precision_specific_caps_are_289_and_555(self):
        self.validate(record(mp(555)), self.deadline)
        self.rejected(record(mp(556)))
        self.validate(record(mp(289), label=80, bits=269), self.deadline)
        self.rejected(record(mp(290), label=80, bits=269))
        self.rejected(record(mp(535), label=80, bits=269))
        for label, bits in ((80, 535), (160, 269), (81, 269), (160, 536),
                            (160.0, 535), (160, 535.0), (True, 535), (160, True)):
            with self.subTest(label=label, bits=bits):
                self.rejected(record(mp(555), label=label, bits=bits))

    def test_phase_path_segments_and_complete_record_context_are_required(self):
        value = mp(555)
        cases = [
            {"phase": "primary", "precision_label": 160, "precision_bits": 535,
             "positive_quadrature": {"reported_error_estimate": value}},
            {"phase": "positive_bin", "precision_label": 160, "precision_bits": 535,
             "integral": {"reported_error_estimate": value}},
            {"phase": "positive_bin", "precision_label": 160, "precision_bits": 535,
             "comparison": {"left": value}},
            {"phase": "positive_bin", "precision_label": 160, "precision_bits": 535,
             "positive_quadrature/reported_error_estimate": value},
            {"phase": "positive_bin", "precision_label": 160, "precision_bits": 535,
             "nested": {"positive_quadrature": {"reported_error_estimate": value}}},
            {"phase": "positive_bin", "precision_label": 160, "precision_bits": 535,
             "positive_quadrature": [{"reported_error_estimate": value}]},
            {"nested": record(value)},
        ]
        for case in cases:
            with self.subTest(case=case):
                self.rejected(case)
        self.rejected(value, path="/positive_quadrature/reported_error_estimate")
        self.rejected(record(value), path="/nested")
        self.assertEqual(self.stats["extended_tuple_count"], 0)

    def test_nondiagnostic_operands_still_use_original_535_bit_decoder(self):
        calls = []
        def observed(value):
            calls.append(value)
            return self.legacy.mp_value(value)
        proxy = types.SimpleNamespace(need=self.legacy.need, check_time=self.legacy.check_time,
                                      mp_value=observed, exact=self.legacy.exact)
        validate, stats = make_validator(proxy)
        operand = mp(535)
        validate({"comparison": {"left": operand}}, self.deadline)
        self.assertEqual(calls, [operand])
        self.assertEqual(stats["legacy_mp_tuple_count"], 1)
        self.assertEqual(stats["diagnostic_tuple_count"], 0)
        with self.assertRaises(ValueError):
            validate({"comparison": {"left": mp(536)}}, self.deadline)

    def test_canonical_diagnostic_tuple_rules_and_exponent_bound(self):
        good = mp(555)["mp"]
        bad_rows = [
            [True, good[1], good[2], good[3]],
            [0, True, good[2], good[3]],
            [0, good[1], True, good[3]],
            [0, good[1], good[2], True],
            [2, good[1], good[2], good[3]],
            [0, good[1], good[2], 554],
            [0, good[1], good[2], -1],
            [0, "", 0, 0], [0, "A", 0, 4], [0, "01", 0, 1],
            [0, "0x1", 0, 1], [0, "2", 0, 2],
            [0, "f" * 140, 0, 555],
            [0, "1", 1000001, 1], [0, "1", -1000001, 1],
            [1, "0", 0, 0], [0, "0", 1, 0], [0, "0", 0, 1],
            [0, "1", 0], tuple(good),
        ]
        for row in bad_rows:
            with self.subTest(row=row):
                self.rejected(record({"mp": row}))
        self.rejected(record({"mp": good, "extra": True}))
        for value in (mp(0), mp(1, 1000000), mp(1, -1000000)):
            self.validate(record(value), self.deadline)
        self.assertEqual(self.stats["extended_tuple_count"], 0)

    def test_exact_rational_rules_stay_with_the_original_decoder(self):
        self.validate({"exact_rational": ["-1", "2"]}, self.deadline)
        for value in (["2", "4"], ["1", "0"], ["-0", "1"], [True, "1"]):
            self.rejected({"exact_rational": value})
        self.rejected({"exact_rational": ["1", "2"], "extra": 0})

    def test_diagnostic_special_and_finite_leaf_rules_match_legacy(self):
        special = {"mp_special_raw": [0, 0, -456, -2],
                   "accepted_numerical_value": False}
        for value in ({"points": [special]},
                      {"arbitrary": {"reported_error_estimate": special}},
                      {"leaves": [None, True, False, 17, "value", 0.5]}):
            self.legacy.validate_lossless(value, self.deadline)
            self.validate(value, self.deadline)
        bad = copy.deepcopy(special)
        bad["accepted_numerical_value"] = True
        self.rejected({"points": [bad]})
        bad = copy.deepcopy(special)
        bad["mp_special_raw"][0] = False
        self.rejected({"points": [bad]})
        self.rejected({"comparison": {"left": special}})
        for value in (float("nan"), float("inf"), float("-inf")):
            self.rejected(value)

    def test_deadline_exception_propagates_at_root_and_during_recursion(self):
        with self.assertRaises(self.legacy.ParentDeadline):
            self.validate(self.fixture, time.perf_counter() - 1)
        sentinel = self.legacy.ParentDeadline("injected recursive deadline")
        calls = []
        def deadline(_):
            calls.append(1)
            if len(calls) == 3:
                raise sentinel
        proxy = types.SimpleNamespace(need=self.legacy.need, check_time=deadline,
                                      mp_value=self.legacy.mp_value, exact=self.legacy.exact)
        validate, stats = make_validator(proxy)
        with self.assertRaises(self.legacy.ParentDeadline) as caught:
            validate({"a": [0, 1]}, self.deadline)
        self.assertIs(caught.exception, sentinel)
        self.assertEqual(len(calls), 3)
        self.assertEqual(stats["extended_tuple_count"], 0)

    def test_installing_adapter_does_not_recurse_into_itself_or_change_gate_decoder(self):
        original = self.legacy.validate_lossless
        decoder = self.legacy.mp_value
        try:
            self.legacy.validate_lossless = self.validate
            self.legacy.validate_lossless(self.fixture, self.deadline)
            self.assertEqual(self.stats["extended_tuple_count"], 1)
            self.assertIs(self.legacy.mp_value, decoder)
        finally:
            self.legacy.validate_lossless = original


if __name__ == "__main__":
    unittest.main(verbosity=2)
