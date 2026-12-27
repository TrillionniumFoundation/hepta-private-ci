import unittest
from collections import Counter
import numpy as np

from .model import SPLITS,Block,totals,finalize,invoice,legacy,serialize


class Selection(unittest.TestCase):
    def test_menus(self):
        self.assertEqual(Counter(sum(k>0 for k in q) for q in SPLITS),{1:3,2:69,3:253})
        self.assertEqual(len(set(SPLITS)),325)

    def test_cap_and_cold(self):
        store={j:((j%24,bytes([j%24])),1) for j in range(72)}
        lanes=[list(range(24*t,24*(t+1))) for t in range(3)]
        log=totals()
        cold=Block({},[[],[],[]],log)
        self.assertFalse(cold.query((1,b"x")).any())
        b=Block(store,lanes,log)
        for i in range(26):
            signals=b.query((i,bytes([i])))
            a,covered=finalize(signals)
            self.assertEqual(len(serialize(a)),488)
            choices=legacy(a,covered)
            if i==0:
                self.assertEqual(choices[1].tobytes(),b"\xff\xff\xff\x0f\xff\x3f")
            k=SPLITS.index((1,3,20))
            self.assertEqual(signals[1,1,k],33*((i<1)+(i<3)+(i<20)))
        bill=invoice(log,2)
        self.assertTrue(np.all(bill[:,:,:,0]==24))
        self.assertEqual(bill[0,0,0,1],123)
        self.assertEqual(bill[1,1,0,1],168)
        self.assertEqual(bill[2,1,0,1],264)

    def test_ordinal_stops_before_matched(self):
        store={j:((j%24,bytes([j%24])),int(j%24==12)) for j in range(72)}
        log=totals()
        b=Block(store,[list(range(24*t,24*(t+1))) for t in range(3)],log)
        i=SPLITS.index((1,0,23))
        b.query((30,b"a"))
        b.query((30,b"a"))
        self.assertEqual(log[1,0,0,1,4],1)
        b.query((0,b"\0"))
        votes=b.query((12,b"\x0c"))
        self.assertEqual(votes[1,0,i],33)
        self.assertEqual(votes[2,0,i],33)
        self.assertEqual(log[1,0,0,1,0],1)
