"""Synthetic invariants only. Run with python -m unittest ...test_field."""
from dataclasses import replace
from unittest import TestCase

import numpy as np

from .field import Cell, Refusal
from .symbols import BoundCell, encode


class FieldTests(TestCase):
    def setUp(self):
        self.cell = Cell("bind.1")

    def rejected(self, action, *args):
        c = self.cell
        previous = c.version, c.history, c.weights(16).tobytes(), c.weights(256).tobytes()
        with self.assertRaises(Refusal):
            action(*args)
        self.assertEqual(previous, (c.version, c.history, c.weights(16).tobytes(), c.weights(256).tobytes()))

    def test_both_arities_and_ordered_pairs(self):
        c = self.cell
        for address, code in [((0,), 0), ((15,), 15), ((0, 15), 7), ((15, 0), 11)]:
            c.write(c.version, address, encode(code))
        c.write(c.version, (0, 15), encode(None))
        for address, code in [((0,), 0), ((15,), 15), ((0, 15), None), ((15, 0), 11)]:
            np.testing.assert_array_equal(c.read(address), encode(code))
        c.weights(16)[:] = 0
        c.read((0,))[:] = 0
        np.testing.assert_array_equal(c.read((0,)), encode(0))

    def test_bad_address_and_bad_values(self):
        c = self.cell
        for key in [(), (1, 2, 3), (True,), (-1,), (16,), (0, 16), (1.,), [5], np.ones(16)]:
            self.rejected(c.write, c.version, key, encode(5))
        for value in [np.ones(4), np.ones((1, 4), np.float32), np.full(4, np.nan, np.float32),
                      np.full(4, np.inf, np.float32), np.array([0, 1, -1, 1], np.float32),
                      np.full(4, 1.0001, np.float32), [1] * 4, encode(None)]:
            self.rejected(c.write, c.version, (1,), value)
        for generation in [True, 0, 1., 1 << 64]:
            with self.assertRaises(Refusal):
                replace(c.version, generation=generation)

    def test_inherited_both_fields_independent(self):
        c = self.cell
        c.write(c.version, (1,), encode(9))
        receipt = c.write(c.version, (1, 1), encode(3))
        self.rejected(c.inherit, c.version, "bind.1")
        self.rejected(c.inherit, receipt.parent, "other")
        branch = c.inherit(c.version, "bind.2")
        self.assertEqual(branch.version.payload, c.version.payload)
        self.assertEqual(branch.version.generation, c.version.generation + 1)
        self.assertFalse(branch.history)
        with self.assertRaises(Refusal):
            branch.undo(branch.version, receipt)
        self.rejected(c.write, branch.version, (0,), encode(0))
        parent = c.version
        for key in [(1,), (1, 1)]:
            r = branch.write(branch.version, key, encode(13))
            self.rejected(c.undo, c.version, r)
            self.assertFalse(np.array_equal(c.read(key), branch.read(key)))
            branch.undo(branch.version, r)
            self.assertEqual(branch.version.payload, parent.payload)
            self.assertEqual(c.version, parent)

    def test_out_of_order_and_replayed_undo(self):
        c = self.cell
        initial = c.version
        a = c.write(c.version, (1,), encode(11))
        b = c.write(c.version, (1, 1), encode(3))
        self.rejected(c.undo, c.version, a)
        self.rejected(c.undo, a.child, b)
        self.rejected(c.undo, c.version, replace(b, address=(1, 2)))
        self.rejected(c.undo, c.version, replace(b, before=(1, -1, 1, 1)))
        self.rejected(c.write, replace(c.version, generation=4), (2,), encode(1))
        self.rejected(c.write, replace(c.version, lineage="0"*64), (2,), encode(1))
        c.undo(c.version, b)
        self.rejected(c.undo, c.version, b)
        self.rejected(c.write, a.child, (1,), encode(9))
        c.undo(c.version, a)
        self.assertEqual(c.version.payload, initial.payload)
        self.assertEqual(c.version.generation, initial.generation + 4)
        self.rejected(c.write, initial, (1,), encode(11))
        c.write(c.version, (1,), encode(11))
        self.rejected(c.undo, c.version, a)

    def test_retention_and_byte_inverse(self):
        c = self.cell = Cell("tiny", depth=2)
        a, b, d = (c.write(c.version, (5,), encode(v)) for v in [0, 15, None])
        self.assertEqual(c.history, (b, d))
        for ticket in (d, b):
            c.undo(c.version, ticket)
            self.assertEqual(c.version.payload, ticket.parent.payload)
        self.rejected(c.undo, c.version, a)
        np.testing.assert_array_equal(c.read((5,)), encode(0))

    def test_payload_corruption(self):
        c = self.cell
        a = c.write(c.version, (1,), encode(5))
        c._fields[256][2, 17] = .0625  # inject a sibling fault
        for method, args in [(c.read, ((1,),)), (c.weights, (16,)), (c.undo, (c.version, a)),
                             (c.write, (c.version, (3,), encode(7))), (c.inherit, (c.version, "new"))]:
            with self.assertRaises(Refusal):
                method(*args)
        self.assertEqual(c.history, (a,))
        self.assertEqual(c.version, a.child)

    def test_policy_rejection_is_not_erasure(self):
        t = np.tile(np.arange(16), (17, 1))
        t[7, 0] = 16
        c = BoundCell("policy", t)
        other = BoundCell("policy", np.zeros_like(t))
        t.fill(16)
        old = c.version
        with self.assertRaises(Refusal):
            c.put(other.version, (1,), 9)
        a = c.put(old, (1,), 7)
        self.assertEqual(a.status, "changed")
        with self.assertRaises(Refusal):
            c.put(old, (1,), 0)
        current = c.version
        self.assertEqual(c.put(current, (1,), 0).status, "refused")
        self.assertEqual(c.put(current, (1,), 7).status, "unchanged")
        self.assertEqual(c.version, current)
        self.assertEqual(c.get((1,)), 7)
        r = c.put(current, (1,), None)
        self.assertIsNone(c.get((1,)))
        c.undo(c.version, r.receipt)
        self.assertEqual(c.get((1,)), 7)

    def test_unsafe_table(self):
        for t in [np.zeros((16, 16), int), np.zeros((17, 16), float), np.full((17, 16), 17),
                  np.full((17, 16), -1), np.zeros((17, 16), bool)]:
            with self.assertRaises(Refusal):
                BoundCell("policy", t)

    def test_corrupt_inverse_rejects_before_publish(self):
        c = self.cell
        r = c.write(c.version, (1,), encode(2))
        bad = replace(r, before=(1, -1, 1, -1))
        c._history = (bad,)  # make the ticket and simulated faulty log agree
        self.rejected(c.undo, c.version, bad)

    def test_generation_limit_rejects_before_publish(self):
        c = self.cell
        c._version = replace(c.version, generation=(1 << 64) - 1)
        self.rejected(c.write, c.version, (3,), encode(7))
        self.rejected(c.inherit, c.version, "limit")
