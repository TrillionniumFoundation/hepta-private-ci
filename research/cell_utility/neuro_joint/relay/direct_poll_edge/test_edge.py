from datetime import datetime,timedelta
from fractions import Fraction as F
import unittest
from ..direct_tick_fold.codec import pack
from .bridge import placement,feed,frame,decode,summarize,expense,MASKS
from .series import bounds,hull


class Test(unittest.TestCase):
    def test_strict(self):
        base = datetime(2026,1,1)
        src = [base+timedelta(seconds=n) for n in (0,0,3)]
        dst = [base+timedelta(seconds=n) for n in (0,1,2,4,5)]
        self.assertEqual(placement(src,dst,1),[0,0,2,2,3])
        self.assertEqual(placement(src,dst,0),[0,2,2,3,3])

    def test_frames(self):
        for p in range(4):
            for a in range(37 if p else 1):
                for z in range(a+1):
                    for k,level in enumerate(MASKS):
                        code = frame(level,p,a,z)
                        self.assertEqual(len(code),2)
                        self.assertEqual(decode(level,code),(p,a,z)[:k]+(0,)*(3-k))
        self.assertEqual(expense(36),(76,2))
        with self.assertRaises(ValueError):
            decode("polls",b"\x41\x00")
        with self.assertRaises(ValueError):
            frame("success",0,1,1)
        with self.assertRaises(ValueError):
            frame("success",2,36,37)
        with self.assertRaises(ValueError):
            decode("arrivals",b"\x80")

    def test_subset(self):
        tape = [(("poll",1,0),[],pack(8,[(0,0),(4,1),(6,1)],True)),
                (("poll",1,2),[],pack(3,[(2,0)],True)),(("assign",1,2),[(0,12,2,2)],None)]
        records,outcome = summarize(tape,4)
        self.assertEqual(records,((0,0,0),(2,4,2),(0,0,0),(0,0,0)))
        self.assertEqual(outcome,(0,12,2,2))

    def test_information(self):
        # Two histories lead to the same first question. Only one pays to ask.
        target = []
        for index,reward in enumerate((5,0)):
            target.append((1,[(("poll",0,2),[(0,0,0,0)],bytes([index])),
                              (("assign",0,index),[(0,2,1,0),(reward,2,1,1)],None)]))
        base = hull(target)[0]
        self.assertEqual(base,[(0,0),(6,5)])
        for mode in MASKS:
            signals = [(w,feed([frame(mode,1,1,i)],tape,[1])) for i,(w,tape) in enumerate(target)]
            self.assertEqual(hull(signals)[0],[(0,0),(3,5)] if mode=="success" else base)
            missed = [(w,feed([frame(mode,1,1,i)],tape,[0])) for i,(w,tape) in enumerate(target)]
            self.assertEqual(hull(missed)[0],base)

    def test_intervals(self):
        self.assertEqual(bounds([(0,0),(3,5)],[(0,0),(6,5)],1,(0,0)),
                         dict(positive=[[0,F(5,4)]],zero=False))
        self.assertEqual(bounds([(0,0)],[(0,0)],1,(5,1)),
                         dict(positive=[[0,F(5,2)]],zero=True))
        self.assertEqual(bounds([(0,0)],[(0,0)],1,(0,0)),
                         dict(positive=[],zero=False))


if __name__=="__main__":
    unittest.main()
