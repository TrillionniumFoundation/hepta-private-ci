from fractions import Fraction
import unittest

import numpy as np

from validate_routes import BAD, RISK, SIZE, budget, code, cube, miss
from readout_gate import program


class TestValidation(unittest.TestCase):
    def test_tail(self):
        self.assertEqual(miss(1),Fraction(SIZE-BAD,SIZE))
        self.assertEqual(miss(2,1),Fraction(SIZE-2,SIZE))
        self.assertEqual(miss(2,SIZE-1),0)
        k = budget()
        self.assertLessEqual(miss(k),RISK)
        self.assertGreater(miss(k-1),RISK)
        self.assertLess(miss(k,BAD+1),miss(k))

    def test_packing(self):
        self.assertTrue(np.array_equal(code(cube()),np.arange(SIZE)))
        with self.assertRaisesRegex(ValueError,"input"):
            code(np.full((2,8),4))

    def test_language(self):
        m = {"ids":np.array([0,1]),"origin":np.arange(4),"maps":np.zeros((1,4,4),int)}
        b = program(m)
        self.assertEqual(len(b),40)
        self.assertEqual(b[:4],bytes([2,0,1,8]))
        self.assertEqual(b[24:],bytes(16))
        m["maps"][0,3,1] = 4
        with self.assertRaisesRegex(ValueError,"maps"):
            program(m)
        m["ids"] = np.array([1,1])
        with self.assertRaisesRegex(ValueError,"ids"):
            program(m)


if __name__=="__main__":
    unittest.main()
