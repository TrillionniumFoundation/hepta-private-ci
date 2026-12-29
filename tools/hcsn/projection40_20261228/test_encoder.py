"""Numerical controls and negative cases for the external event40 profile."""
from dataclasses import replace
import json
import unittest

import numpy as np

from .encoder import (Q, SIZES, External40, bounded, c, check_words, coefficients, evaluate, heads,
                      identity, legacy_digest, nearest, quantize, truncate)


class TestProjection(unittest.TestCase):
    def setUp(self):
        self.parent = identity("local only")
        self.encoder = External40(2048, self.parent)
        self.descriptor = self.encoder.describe()
        self.port = self.encoder.downstream(self.descriptor)

    def test_signed_rounding(self):
        x = np.array([-7, -5, -3, -1, 1, 3, 5, 7], "<i8")*(Q//2)
        np.testing.assert_array_equal(nearest(x), [-4, -2, -2, 0, 0, 2, 2, 4])
        np.testing.assert_array_equal(truncate(x), [-3, -2, -1, 0, 0, 1, 2, 3])
        self.assertEqual(quantize(x/Q**2).tolist(), nearest(x).tolist())
        # Bias must enter before the head's division, even at a sign crossing.
        x = np.zeros((1, 40), "<i8")
        x[0, 0] = -1
        w = np.zeros((28, 40), "<i8")
        w[0, 0] = Q//2
        b = np.ones(28, "<i8")
        self.assertEqual(evaluate(x, w, b)[0, 0, 0], 0)
        self.assertEqual(truncate(x @ w.T)[0, 0] + b[0], 1)

    def test_no_slicing(self):
        for d in SIZES.values():
            enc = External40(d, self.parent)
            for invalid in (np.zeros((1, 40), "f4"), np.zeros((1, d-1), "f4"),
                            np.zeros((1, d), "f8"), np.zeros(d, "f4")):
                with self.assertRaises(ValueError):
                    enc.encode(None, invalid)
            impulse = np.zeros((1, d), "<i8")
            impulse[0, -1] = Q
            value = nearest(impulse @ quantize(coefficients(d)).T)[0, 0]
            self.assertEqual(value, round(Q*8/d))
            self.assertGreater(value, 0)

    def test_dimensions(self):
        pins = self.descriptor["source_pins"]
        for i, o in ((1024, 512), (40, 40)):
            legacy_digest(pins, np.zeros((o, i), "<i8"), np.zeros(o, "<i8"))
        for i, o in ((1025, 40), (2048, 40), (2560, 40), (40, 513), (0, 40), (40, 0)):
            with self.assertRaises(ValueError):
                legacy_digest(pins, np.zeros((o, i), "<i8"), np.zeros(o, "<i8"))
        with self.assertRaises(c.ContractError):
            replace(self.port, input_width=513)
        with self.assertRaises(c.ContractError):
            replace(self.port, output_width=257)
        for d in SIZES.values():
            replace(self.port, port="shared_encoder_v1", input_width=d, output_width=d)

    def test_range_and_overflow(self):
        self.assertEqual(quantize([-8., 8.]).tolist(), [-8*Q, 8*Q])
        for value in (np.nan, np.inf, np.nextafter(8., 9.), -8.001, True):
            with self.assertRaises(ValueError):
                quantize([value])
        for value in (-8*Q-1, 8*Q+1):
            with self.assertRaises(ValueError):
                check_words(np.array([value], "<i8"))
        dense = np.full((1, 1024), 8*Q, "<i8")
        with self.assertRaises(ValueError):
            bounded(dense, dense)
        with self.assertRaises(ValueError):
            evaluate(np.full((1, 40), 8*Q, "<i8"), *heads([1.]*4))

    def test_descriptor_round_trip_and_rejection(self):
        obj = json.loads(json.dumps(self.descriptor))
        self.assertEqual(self.encoder.downstream(obj), self.port)
        alternate = External40(2048, identity("other parent"))
        with self.assertRaises(ValueError):
            alternate.downstream(obj)
        with self.assertRaises(ValueError):
            self.encoder.downstream({**obj, "source_width": 1024})
        with self.assertRaises(ValueError):
            self.encoder.downstream({**obj, "projected_normalizer": self.parent})
        with self.assertRaises(ValueError):
            External40(2048, "0"*64)
        with self.assertRaises(ValueError):
            self.encoder.downstream(obj, generation=0)

    def test_digest_pins(self):
        pins = self.descriptor["source_pins"]
        w = np.eye(40, dtype="<i8")*Q
        b = np.zeros(40, "<i8")
        original = legacy_digest(pins, w, b)
        self.assertEqual(original[0], self.descriptor["legacy_identity_projection"])
        self.assertEqual(original[1], self.descriptor["projected_normalizer"])
        with self.assertRaises(ValueError):
            legacy_digest(["0"*64, *pins[1:]], w, b)
        with self.assertRaises(ValueError):
            legacy_digest(pins, w, b[:-1])
        for field in (w, b):
            field.flat[-1] -= 1
            after = legacy_digest(pins, w, b)
            self.assertTrue(all(a != b for a, b in zip(original, after)))
            field.flat[-1] += 1

    def test_generation_and_parent_clock(self):
        clock = c.EventClock()
        scope = c.EventScope("local", "unit", self.parent, "one")
        event = c.EventEnvelope(scope, self.port, 1, 1, 2, self.parent, self.parent, self.parent)
        clock.commit(event)
        stale = replace(event, logical_sequence=2)
        for bad in (event, replace(stale, binding=replace(self.port, generation=2)),
                    replace(stale, binding=replace(self.port, encoder_digest=identity("other")))):
            with self.assertRaises(c.ContractError):
                clock.commit(bad)
            self.assertIs(clock.previous, event)
        clock.commit(stale)

    def test_analytic_heads(self):
        x = np.zeros((1, 40), float)
        x[0, [0, 8, 12, 32, 36]] = [1., .25, 1., .5, -.25]
        y = evaluate(quantize(x), *heads([1.5]*4))
        np.testing.assert_array_equal(y[0, :, 0]/Q, [1., -.25, .5625, .1875, .5, .1875, .75])
        for bad in ([1., 1.], [-1.]*4, [3.]*4, [np.nan]*4):
            with self.assertRaises(ValueError):
                heads(bad)


if __name__ == "__main__":
    unittest.main()
