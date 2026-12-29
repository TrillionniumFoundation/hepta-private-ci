import copy
import unittest

import numpy as np

from .check_native_stream import (PANEL, Q, WIDTH, brier, changes, coverage, decisions,
                                  describe, digest, directions, identity, q24_affine_oracle,
                                  q24_changing_oracle)
from ..renewal_evidence_20261228.program import roles
from ..direct_stem_20261227.program import dct_basis


class NativeReview(unittest.TestCase):
    def test_analytic_heads(self):
        for width in WIDTH.values():
            basis = dct_basis(width)
            for name, actual in directions(width).items():
                source = roles(basis, name)
                for a, b in zip(actual, source):
                    np.testing.assert_array_equal(a, b)

    def test_action_mask_and_threshold(self):
        scores = np.array([[1., 0., 2., 0.], [3., .1, 4., 0.], [0., -.1, 1., 0.]])
        allow = np.tile(np.array([False, True, False, False]), (3, 1))
        np.testing.assert_array_equal(decisions(scores, allow), [0, 2, 0])
        allow[1, 2] = True
        with self.assertRaises(ValueError):
            decisions(scores, allow)
        values = np.array([3.]*7+[.5, -1., 2.]*40)
        y = [1, 0, 1]*40
        self.assertEqual(brier(values, y), .25/3)
        self.assertEqual(changes(values, np.full(127, .5)), 40)
        stats = describe(values, values, y)
        self.assertEqual(stats["clipped"], 80)
        self.assertEqual(stats["false_positives"], 0)

    def test_mismatched_sequence(self):
        y = [0, 1]*64
        panel = [dict(y=y, repo="example", workflow=42)]
        raw = np.zeros((128, 16), dtype="<f4")
        raw[:, 0] = 2*np.array(y)-1
        raw[:, [4, 12]] = 1
        full = np.hstack((raw, np.sqrt(1-raw*raw)))
        record = dict(stream=0, repo="example", workflow=42, n=128, active_lane=0,
                      panel_hash=PANEL, inputs=digest(full))
        identity(panel, record)
        for field, value in (("active_lane", 1), ("workflow", 43), ("inputs", "bad")):
            with self.assertRaises(ValueError):
                identity(panel, dict(record, **{field: value}))
        changed = copy.deepcopy(panel)
        changed[0]["y"][-1] = 0
        with self.assertRaises(ValueError):
            identity(changed, record)
        with self.assertRaises(ValueError):
            coverage(dict(tensors=0), "0.1B")

    def test_integer_rows(self):
        rng = np.random.default_rng(425)
        x, w, b = rng.uniform(-2, 2, (5, 103)), rng.uniform(-.2, .2, (5, 103)), rng.uniform(0, 1, 5)
        expected = [sum(int(round(a*Q))*int(round(c*Q)) for a, c in zip(u, v))/(Q*Q)
                    + round(p*Q)/Q for u, v, p in zip(x, w, b)]
        np.testing.assert_array_equal(q24_changing_oracle(x, w, b), np.float32(expected))
        np.testing.assert_array_equal(q24_affine_oracle(x, w, b).diagonal(), np.float32(expected))
        with self.assertRaises(ValueError):
            q24_changing_oracle(x*1024, w*1024, b)
