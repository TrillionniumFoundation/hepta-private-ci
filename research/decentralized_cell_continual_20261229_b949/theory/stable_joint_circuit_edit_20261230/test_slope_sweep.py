"""Exact ray controls and a fixed four-width implementation timing diagnostic."""
import ast
from fractions import Fraction as F
import hashlib
import inspect
import itertools
import json
from pathlib import Path
import time
import unittest

import stable_joint_circuit_edit as candidate
from slope_sweep_20261231 import baseline_stable_joint_circuit_edit as baseline
from test_stable_joint_circuit_edit import signed_halfspace_cap


class SlopeSweepControls(unittest.TestCase):
    def assert_cap(self, x, d, w, bound):
        cap = candidate.absolute_ray_limit(x, d, w, bound)
        self.assertEqual(cap, signed_halfspace_cap(x, d, w, bound))
        value = lambda a: sum((v * abs(b + a * step) for b, step, v in zip(x, d, w)), F(0))
        self.assertLessEqual(value(cap), bound)
        if cap < 1:
            self.assertGreater(value((cap + 1) / 2), bound)
        return cap

    def test_01_exhaustive_two_coordinate_signed_halfspaces(self):
        count = 0
        for x in itertools.product((-2, 0, 1), repeat=2):
            for d in itertools.product((-3, -1, 0, 2, 4), repeat=2):
                for w in itertools.product((1, 2), repeat=2):
                    f0 = sum(v * abs(b) for b, v in zip(x, w))
                    for slack in (0, 1, F(3, 2)):
                        self.assert_cap(x, d, w, f0 + slack)
                        count += 1
        self.assertEqual(count, 2700)
        print(json.dumps({'control':'exhaustive_signed_halfspaces','cases':count,'halfspaces_per_case':4}), flush=True)

    def test_02_rational_one_through_four_coordinate_oracle(self):
        count = 0
        halfspaces = 0
        for width in range(1, 5):
            for k in range(40):
                x = tuple(F(((k + 3) * (j + 5)) % 13 - 6, 1 + (k + j) % 4) for j in range(width))
                d = tuple(F(((k + 7) * (j + 2)) % 17 - 8, 1 + (2 * k + j) % 3) for j in range(width))
                w = tuple(F(1 + (k + j) % 5, 1 + j % 2) for j in range(width))
                bound = sum((v * abs(b) for b, v in zip(x, w)), F(0)) + F(k % 4, 3)
                self.assert_cap(x, d, w, bound)
                count += 1
                halfspaces += 2 ** width
        self.assertEqual((count, halfspaces), (160, 1200))
        print(json.dumps({'control':'rational_signed_halfspaces','cases':count,'halfspaces':halfspaces}), flush=True)

    def test_03_coincident_endpoint_flat_and_large_bit_boundaries(self):
        huge = 2 ** 256
        cases = [
            ((0, 0), (1, -1), (1, 1), 0),
            ((1, 1), (-1, -1), (1, 2), 3),
            ((-1, -2), (2, 4), (1, 3), 7),
            ((1, 0), (0, 0), (2, 3), 2),
            ((1, -1), (1, 1), (1, 1), 2),
            ((-1, 0), (2, 1), (1, 1), 1),
            ((F(1, huge), F(-3, huge)), (F(-2, huge), F(6, huge)), (huge, 1), F(1) + F(3, huge)),
        ]
        for x, d, w, bound in cases:
            with self.subTest(base=x, direction=d):
                self.assert_cap(x, d, w, bound)
        print(json.dumps({'control':'special_boundaries','cases':len(cases),'maximum_declared_input_bits':257}), flush=True)

    def test_04_large_origin_coincident_and_distinct_events(self):
        n = 4096
        self.assertEqual(candidate.absolute_ray_limit((0,) * n, tuple(1 if j % 2 else -1 for j in range(n)), (1,) * n, 32), F(1, 128))
        n = 2048
        self.assertEqual(candidate.absolute_ray_limit((F(-1, 3),) * n, (1,) * n, (1,) * n, F(n, 3)), F(2, 3))
        x = tuple(F(-j, 2 * n) for j in range(1, n + 1))
        self.assertEqual(candidate.absolute_ray_limit(x, (1,) * n, (1,) * n, -sum(x)), F(n + 1, 2 * n))
        print(json.dumps({'control':'large_event_shapes','widths':[4096,2048,2048],'exact_expected_caps':['1/128','2/3',str(F(n + 1, 2 * n))]}), flush=True)

    def test_05_only_the_ray_limit_function_changes(self):
        old_bytes = Path(baseline.__file__).read_bytes()
        self.assertEqual(hashlib.sha1(b'blob ' + str(len(old_bytes)).encode() + b'\0' + old_bytes).hexdigest(), '6bad323d03947d20d6450f5b8ed46b74455f7b8e')
        old, new = ast.parse(old_bytes), ast.parse(Path(candidate.__file__).read_bytes())
        for tree in (old, new):
            tree.body = [node for node in tree.body if not (isinstance(node, ast.FunctionDef) and node.name == 'absolute_ray_limit')]
        self.assertEqual(ast.dump(old, include_attributes=False), ast.dump(new, include_attributes=False))
        self.assertEqual(str(inspect.signature(candidate.absolute_ray_limit)), str(inspect.signature(baseline.absolute_ray_limit)))

    def test_06_fixed_distinct_event_timing_and_exact_old_agreement(self):
        rows = []
        for n in (64, 128, 256, 512):
            x = tuple(F(-j, 2 * n) for j in range(1, n + 1))
            d, w, bound = (1,) * n, (1,) * n, -sum(x)
            started = time.perf_counter_ns()
            old = baseline.absolute_ray_limit(x, d, w, bound)
            old_ns = time.perf_counter_ns() - started
            started = time.perf_counter_ns()
            new = candidate.absolute_ray_limit(x, d, w, bound)
            new_ns = time.perf_counter_ns() - started
            self.assertEqual(old, new)
            self.assertEqual(new, F(n + 1, 2 * n))
            rows.append({'width':n,'baseline_ns':old_ns,'sweep_ns':new_ns,'alpha':str(new),'repetitions_each':1})
        print(json.dumps({'control':'fixed_timing_diagnostic','rows':rows,'timing_threshold_used':False,'not_a_training_speed_claim':True}), flush=True)


if __name__ == '__main__':
    unittest.main(verbosity=2)
