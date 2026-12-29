import unittest

import numpy as np

from memory_count import Table,score,adapt


class TestCache(unittest.TestCase):
    def setUp(self):
        self.t = Table([b"abcabcabdad",b"aaabbca"],np.full((256,256),1/256))

    def test_mass(self):
        for prefix in (b"ab",b"abab",b"abcabcab",b"abcdcbadca"):
            for boundary in (0,2):
                sums = sum(self.t.block(prefix+bytes([x]),4,boundary)[-1] for x in range(256))
                np.testing.assert_allclose(sums,1.,atol=1.e-13,rtol=0.)

    def test_clear(self):
        s = bytes([1,2,1,2])*35
        p = self.t.block(s,4)
        for prefix in (b"abcde",bytes([2,1])*32):
            q = self.t.block(prefix+s,4,len(prefix))
            np.testing.assert_array_equal(p[4:],q[len(prefix)+4:])

    def test_order(self):
        a = self.t.block(b"abcabc",16)
        np.testing.assert_array_equal(a,self.t.block(b"abcabcz",16)[:len(a)])
        self.assertGreater(a[-1,1],a[-1,0])
        self.assertEqual(a[0,1],1/256)
        self.assertAlmostEqual(adapt({1:4,-1:9},1,.5,4),6/13)
        self.assertGreater(score(a[:,1]),0)

    def test_reject(self):
        for s in (b"",b"a"):
            with self.assertRaises(ValueError):
                self.t.block(s,4)


if __name__=="__main__":
    unittest.main()
