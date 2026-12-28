from unittest import TestCase

import numpy as np

from resample_source import canonical,order
from resample_trial import summarize


class Resample(TestCase):
    def test_normalized_disjoint(self):
        self.assertEqual(canonical([("a",0),("Ａ",1),("b",0),("c",0),("d",1)],
                                   [(" B ",0),("e",0),("  E",0),("z",1)],[3]),([4],[3]))

    def test_nested_order_uses_source_ids(self):
        ids=np.arange(100,160)
        y=np.arange(60)%3
        a=order("c",2,ids,y,3)
        b=order("c",2,ids[::-1],y[::-1],3)
        for n,sel in a.items():
            self.assertEqual(len(set(sel)),n*3)
            np.testing.assert_array_equal(np.bincount(y[sel]),[n]*3)
            np.testing.assert_array_equal(ids[sel],ids[::-1][b[n]])
        self.assertLess(set(a[2]),set(a[5]))
        self.assertLess(set(a[5]),set(a[10]))
        self.assertFalse(np.array_equal(a[10],order("c",3,ids,y,3)[10]))

    def test_invalid_quota(self):
        self.assertRaises(ValueError,order,"d",3,np.arange(19),np.arange(19)%2,2)
        self.assertRaises(ValueError,order,"c",3,np.zeros(20),np.arange(20)%2,2)

    def test_exact_boundary(self):
        good=dict(hits=[9,8,9,9,6],original_gate=False)
        tie=dict(hits=[9,9,9,9,6],original_gate=False)
        loss=dict(hits=[5,5,6,5,9],original_gate=False)
        for w in [56,57]:
            self.assertEqual(summarize([good]*w+[tie]*(63-w)+[loss])["passes"],w==57)
        self.assertFalse(summarize([good]*57+[dict(hits=[0,10,5,5,4],original_gate=False)]*7)["passes"])
        self.assertEqual(summarize([dict(hits=[8,7,6,9,5],original_gate=False)]*64)["successes"],0)
        self.assertRaises(ValueError,summarize,[good]*63)
