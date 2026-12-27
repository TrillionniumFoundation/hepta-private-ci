"""The smaller sidecar allows collisions in the value, never in the identifier."""
import unittest
from .mapping import encode,decode


class Codec(unittest.TestCase):
    def test_collision(self):
        case = {144:1439,1:0,13:1}
        self.assertEqual(decode(encode(case,False),False),{1:0,13:0,144:179})
        self.assertEqual(decode(encode(case,True),True),case)

    def test_invalid(self):
        for raw in (b"",bytes([0]),bytes([1,1]),bytes([1,1,180]),bytes([2,1,9,1,4])):
            with self.assertRaises((ValueError,AssertionError,ArithmeticError,RuntimeError)):
                decode(raw,False)
