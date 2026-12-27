"""Invariance, single-slot reversal and nonempty dictionary."""
import unittest
from .invariance import certificate, quotient, contexts


class Invariance(unittest.TestCase):
    def test_cube_without_origin(self):
        self.assertEqual(quotient(63), {0: list(range(1, 64))})
        self.assertEqual(len(quotient(0)), 63)

    def test_nonempty_already_discloses(self):
        self.assertEqual(quotient(4)[0], [4])
        self.assertEqual(quotient(4)[1], [1, 5])

    def test_two_directions_per_origin(self):
        self.assertEqual(len(set(contexts())), 12)
        for v, u in contexts():
            self.assertEqual(v & u, 0)
            self.assertEqual(2*v.bit_count()+6*u.bit_count(), 16)

    def test_any_protected_slot_forces_a_wait_in_some_context(self):
        for p in range(64):
            self.assertEqual(certificate(p)["ambiguous"] > 0, p != 0)
