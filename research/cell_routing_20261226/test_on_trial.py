import unittest

import numpy as np

from compact import D, moments, solve, q24
from on_trial import Shadow


class TestOnline(unittest.TestCase):
    def setUp(self):
        self.x = np.zeros((7,D),np.uint8)
        self.x[:,[-1,1,16]] = 1
        self.x[4:,17] = 1
        self.y = np.arange(7)%2
        self.base = moments(self.x,self.y,2)
        self.online = Shadow(self.base)

    def test_predict_first(self):
        s = self.online
        with self.assertRaisesRegex(ValueError,"trial"):
            s.settle(0,self.y,True,True)
        pred = s.begin(0,self.x)
        self.assertTrue(np.array_equal(*pred))
        with self.assertRaisesRegex(ValueError,"order"):
            s.begin(1,self.x)
        with self.assertRaisesRegex(ValueError,"trial"):
            s.settle(1,self.y,True,True)
        with self.assertRaisesRegex(ValueError,"targets"):
            s.settle(0,self.y+1,True,True)
        self.assertEqual(s.rows,0)
        s.settle(0,self.y,True,True)
        self.assertEqual(s.rows,7)
        self.assertTrue(np.array_equal(q24(s.w),q24(solve(2*self.base))))
        with self.assertRaisesRegex(ValueError,"order"):
            s.begin(0,self.x)

    def test_eligibility(self):
        s = self.online
        for i,(a,b) in enumerate(((False,True),(False,False),(True,False))):
            s.begin(i,self.x)
            with self.assertRaisesRegex(ValueError,"grant"):
                s.settle(i,None,a,int(b))
            s.settle(i,None,a,b)
        self.assertTrue(np.array_equal(s.w,s.initial))
        self.assertEqual(s.rows+s.accepted,0)

    def test_sealed(self):
        s = self.online
        s.begin(1,self.x)
        self.x.fill(0)
        s.settle(1,self.y,True,True)
        self.assertTrue(np.array_equal(q24(s.w),q24(solve(2*self.base))))

    def test_later_rows(self):
        s = self.online
        s.begin(0,self.x)
        s.settle(0,self.y[::-1],True,True)
        before,after = s.begin(1,self.x)
        s.settle(1,None,False,True)
        self.x[2:,16] = 0
        b,a = s.begin(2,self.x)
        self.assertTrue(np.array_equal(b[:2],before[:2]))
        self.assertTrue(np.array_equal(a[:2],after[:2]))


if __name__=="__main__":
    unittest.main()
