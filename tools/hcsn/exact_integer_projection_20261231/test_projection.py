"""Mechanical ABI, numerical-mass and no-fallback checks; no native claims."""
from fractions import Fraction
import random
import struct
import unittest
from unittest.mock import patch

from . import build, cases, raw


class ProjectionTests(unittest.TestCase):
    def test_generator_matches_complete_source(self):
        self.assertEqual(build.source().encode(), raw.Path(raw.__file__).with_name("exact_project_q30.hepta").read_bytes())

    def test_exact_oracle_grid_and_readonly_clock(self):
        for masses, clock, expected in (([1, 1], 0, (raw.Q30//2,)*2),
                                         ([3, 1], 0xffffffff, (3*raw.Q30//4, raw.Q30//4)),
                                         ([raw.Q30, 1], 42, (raw.Q30-1, 0))):
            payload = raw.pack_input(masses, 2, clock)
            code, after = raw.reference(payload, raw.pack_output(1, 2, clock))
            self.assertEqual(code, 0)
            self.assertEqual(raw.parse_output(after), (1, 2, clock, expected))
            self.assertEqual(raw.parse_input(payload)[3], tuple(masses))

    def test_floor_mass_and_normalized_projection_error(self):
        rng = random.Random(0x45495031)
        for count in (2, 4, 16, 128):
            for bits in (1, 32, 64, 255):
                masses = [rng.getrandbits(bits)+1 for _ in range(count)]
                limbs = max(2, max(m.bit_length() for m in masses)//32+1)
                code, after = raw.reference(raw.pack_input(masses, limbs), raw.pack_output(count//2, limbs))
                self.assertEqual(code, 0)
                q = raw.parse_output(after)[3]
                total, quantized = sum(masses), sum(q)
                deficit = raw.Q30-quantized
                self.assertTrue(0 <= deficit < count)
                self.assertTrue(all(qi*total <= raw.Q30*mi < (qi+1)*total for mi, qi in zip(masses, q)))
                epsilon = sum(abs(Fraction(mi, total)-Fraction(qi, quantized)) for mi, qi in zip(masses, q))
                self.assertLessEqual(epsilon, Fraction(2*deficit, raw.Q30))

    def test_boundaries_reject_before_any_output_change(self):
        plan = cases.boundaries()
        self.assertEqual(sum(c["expected_status"] != 0 for c in plan), 18)
        for item in plan:
            before = bytes.fromhex(item["before_hex"])
            code, after = raw.reference(bytes.fromhex(item["input_hex"]), before)
            self.assertEqual(code, item["expected_status"])
            if code:
                self.assertEqual(after, before)
            else:
                raw.parse_output(after)

    def test_output_requires_canonical_scratch_and_mass(self):
        payload = raw.pack_input([1, 2], 2)
        _, valid = raw.reference(payload, raw.pack_output(1, 2))
        bad = bytearray(valid)
        bad[-1] = 1
        with self.assertRaises(ValueError): raw.parse_output(bytes(bad))
        for value in (0, raw.Q30, 0xffffffff):
            bad = bytearray(valid)
            struct.pack_into("<II", bad, 16, value, value)
            with self.assertRaises(ValueError): raw.parse_output(bytes(bad))

    def test_transport_failure_has_no_fallback(self):
        projection = raw.NativeProjection.__new__(raw.NativeProjection)
        projection.calls = []
        with patch.object(projection, "run", side_effect=RuntimeError("transport probe")) as run:
            with self.assertRaisesRegex(RuntimeError, "transport probe"):
                projection.project(raw.pack_input([1, 1], 2))
        self.assertEqual(run.call_count, 1)
        self.assertEqual(projection.calls, [])


if __name__ == "__main__":
    unittest.main()
