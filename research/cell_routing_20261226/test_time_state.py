import unittest

import numpy as np

from compact import Batch, D, Q
from time_state import masks, state, tick


def fixture(symbols):
    x = np.zeros((len(symbols),D),np.uint8)
    x[np.arange(len(symbols)),symbols] = 1
    x[:,64] = 1
    z = np.zeros(len(x),int)
    return Batch(x,z.copy(),z.copy(),z.copy(),z.copy(),np.arange(len(x)),16)


class TestState(unittest.TestCase):
    def test_rounding(self):
        h = [1,3,5,7,9,11,13,15]*2
        s,mask = tick(h,16)
        self.assertEqual(s,[0,2,2,4,4,6,6,8]*2)
        self.assertEqual(mask,(1<<7)+(1<<15)+(1<<5))
        self.assertEqual(tick([0]*16,16),([0]*16,0))

    def test_ties(self):
        h,m = tick([2]*16,14)
        self.assertEqual(h[14],Q+1)
        self.assertEqual(m,3+(1<<14))

    def test_scope(self):
        b = fixture([16,2,1,0,16,1,0,1])
        b.group[4:] = 1
        b.step[4:] -= 4
        self.assertEqual(masks(b).tolist(),[0,4,6,7,0,2,3,3])
        cut = b.subset(slice(4,None))
        self.assertTrue(np.array_equal(state(cut,"both").x,state(b,"both").x[4:]))
        with self.assertRaisesRegex(ValueError,"step"):
            masks(b.subset(slice(1,4)))

    def test_prefix(self):
        indices = [16,3,4,5,6,1]
        first = fixture(indices+[7,7,7])
        rest = fixture(indices+[5,6,5])
        self.assertTrue(np.array_equal(state(first,"both").x[:6],state(rest,"both").x[:6]))
        self.assertEqual(masks(first)[4],(1<<4)+(1<<5)+(1<<6))
        first.y.fill(9)
        self.assertTrue(np.array_equal(state(first,"both").x[:6],state(rest,"both").x[:6]))

    def test_width(self):
        with self.assertRaisesRegex(ValueError,"clock"):
            state(fixture([16]*257),"clock")
        with self.assertRaisesRegex(ValueError,"tick"):
            tick([0]*16,17)
        x = fixture([1,5,6])
        x.x[0,2] = 1
        with self.assertRaisesRegex(ValueError,"last symbol"):
            masks(x)


if __name__=="__main__":
    unittest.main()
