"""Differential native checks against direct floating-point order, without ML."""

import argparse
import gzip
import hashlib
import itertools
import json
from pathlib import Path
import platform
import random
import struct
import sys
import unittest

import signed_scores
from signed_scores import NativeF32Selector, binary32_rank


def f32_from_bits(bits):
    return struct.unpack("<f", struct.pack("<I", bits))[0]


RECORDS = []


class SignedScoreChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.selector = NativeF32Selector()

    def check_choice(self, scores, costs, budget, allowed, group):
        legal = [i for i in range(len(scores)) if allowed & (1 << i) and costs[i] <= budget]
        expected = max(legal, key=lambda i: (scores[i], -i)) if legal else None
        before = self.selector.native_calls
        observed = self.selector.choose(scores, costs, budget, allowed)
        RECORDS.append(dict(group=group, scores=list(scores), costs=list(costs),
                            budget=budget, allowed=allowed, expected=expected,
                            observed=observed, passed=observed == expected))
        self.assertEqual(self.selector.native_calls, before + 1)
        self.assertEqual(observed, expected)
        return observed

    def test_signed_order_and_zero(self):
        values = [f32_from_bits(bits) for bits in
                  (0xff7fffff, 0xbf800000, 0x80800000, 0x807fffff, 0x80000001,
                   0x80000000, 0, 1, 0x007fffff, 0x00800000, 0x3f800000, 0x7f7fffff)]
        for left, right in itertools.product(values, repeat=2):
            self.assertEqual(binary32_rank(left) < binary32_rank(right), left < right)
            self.assertEqual(binary32_rank(left) == binary32_rank(right), left == right)
            self.check_choice([left, right], [0, 0], 0, 3, "boundary_signed_order")
        self.assertEqual(binary32_rank(-0.0), binary32_rank(0.0))

    def test_cost_mask_and_padding_boundaries(self):
        values = [-1.0, -0.5, -0.25, -0.125]
        for count in range(1, 5):
            for mask in range(1 << count):
                for budget in (0, 1, 2**31 - 1, 2**31, 2**32 - 2, 2**32 - 1):
                    for costs in ([0] * count, [budget] * count,
                                  [0, 1, 2**31, 2**32 - 1][:count]):
                        self.check_choice(values[:count], costs, budget, mask, "cost_mask_padding")

    def test_near_ties_and_true_ties(self):
        neighborhoods = (0, 1, 0x007fffff, 0x00800000, 0x3eaaaaab,
                         0x3f000000, 0x3f800000, 0x7f7ffffe,
                         0x80000000, 0x80000001, 0x80800000, 0xbf000000, 0xff7ffffe)
        for bits in neighborhoods:
            values = [f32_from_bits(bits), f32_from_bits(bits + 1)]
            for ordered in (values, values[::-1], [values[0]] * 4):
                self.check_choice(ordered, [0] * len(ordered), 0,
                                  (1 << len(ordered)) - 1, "adjacent_f32_and_ties")

    def test_nonfinite_inexact_and_u32_rejections(self):
        invalid_scores = (float("nan"), float("inf"), -float("inf"),
                          0.1, 1e40, 1e-50, 2**1000 + 1, True, "0.5", None)
        before = self.selector.native_calls
        for score in invalid_scores:
            with self.assertRaises(ValueError):
                self.selector.choose([score], [0], 0, 1)
            with self.assertRaises(ValueError):
                self.selector.choose([score], [0], 0, 0)
        invalid = (([], [], 0, 0), ([0.0] * 5, [0] * 5, 0, 31),
                   ([0.0], [], 0, 1), ([0.0], [0], -1, 1),
                   ([0.0], [0], 2**32, 1), ([0.0], [0], True, 1),
                   ([0.0], [-1], 0, 1), ([0.0], [2**32], 0, 1),
                   ([0.0], [True], 0, 1), ([0.0], [0.0], 0, 1),
                   ([0.0], [0], 0, 2), ([0.0], [0], 0, -1),
                   ([0.0], [0], 0, True), ([0.0], [0], 0, 256))
        for arguments in invalid:
            with self.assertRaises(ValueError):
                self.selector.choose(*arguments)
        self.assertEqual(before, self.selector.native_calls)
        RECORDS.append(dict(group="input_rejections", rejected_cases=2 * len(invalid_scores) + len(invalid),
                            native_calls=0, passed=True))

    def test_representable_integer_values(self):
        for scores in ((-(2**100), -1, 0, 2**100), (2**24, 2**24 + 2), (0, 0, 0)):
            self.check_choice(scores, [0] * len(scores), 0, (1 << len(scores)) - 1,
                              "representable_integer")
        with self.assertRaises(ValueError):
            binary32_rank(2**24 + 1)

    def test_deterministic_finite_random_differential(self):
        generator = random.Random(20261220)
        for _ in range(8192):
            count = generator.randrange(1, 5)
            values = []
            while len(values) < count:
                bits = generator.getrandbits(32)
                if (bits >> 23) & 255 != 255:
                    values.append(f32_from_bits(bits))
            self.check_choice(values, [generator.getrandbits(32) for _ in range(count)],
                              generator.getrandbits(32), generator.randrange(1 << count),
                              "finite_random")

    def test_hia_signed_critic_differs_from_actor(self):
        # A probability-argmax control and a continuation-value control are
        # different policies. The native action must follow the supplied Q.
        scores, costs = [-0.5, -0.125, -0.25], [0, 4, 8]
        observed = self.check_choice(scores, costs, 8, 7, "negative_continuation")
        self.check_choice(scores, costs, 3, 7, "reserved_budget")
        self.assertEqual(observed, 1)
        self.assertNotEqual(max(range(3), key=lambda i: [0.75, 0.125, 0.125][i]), 1)
        # Padding's zero bits cannot act as a higher-valued free action.
        self.check_choice([-1.0], [0], 0, 1, "negative_single_action")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=False)
    result = unittest.TextTestRunner(verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(SignedScoreChecks))
    raw = "".join(json.dumps(row, sort_keys=True, allow_nan=False) + "\n" for row in RECORDS).encode()
    cases = args.output_dir / "native_cases.jsonl.gz"
    cases.write_bytes(gzip.compress(raw, mtime=0))
    source = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
              for p in (Path(signed_scores.__file__), Path(__file__))}
    report = dict(schema="hepta.ndu.hia-signed-scores.v1", passed=result.wasSuccessful(),
                  protocol=signed_scores.PROTOCOL, tests=result.testsRun,
                  native_calls=SignedScoreChecks.selector.native_calls,
                  logged_native_cases=sum("observed" in row for row in RECORDS),
                  mismatch_count=sum(not row["passed"] for row in RECORDS),
                  failures=len(result.failures), errors=len(result.errors),
                  elf_sha256=signed_scores.ELF_SHA256, source_sha256=source,
                  original_cases_sha256=hashlib.sha256(raw).hexdigest(),
                  original_cases_bytes=len(raw), archived_cases_sha256=hashlib.sha256(cases.read_bytes()).hexdigest(),
                  random_seed=20261220, python=sys.version, platform=platform.platform(),
                  scope="Supplied finite F32 ranks and known u32 reservations; no critic learning or generation quality claim")
    (args.output_dir / "report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps(report, sort_keys=True, allow_nan=False))
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
