import unittest
from itertools import product
from .service import (proceed,parse,stored,OBS,WAIT,B,erase,choose,OWNERS,sensitivity)


class Fold(unittest.TestCase):
    def test_stop(self):
        for k in range(21):
            for a,b in product(range(9),repeat=2):
                v=[a]*k+[b]*(20-k)
                possible=False
                for j in range(21):
                    u=erase(v,j)
                    possible|=max(sum(u),8*len(u)-sum(u))>=(112 if j<20 else 120)
                self.assertEqual(possible,proceed(v))

    def test_counterexample(self):
        pilots=[6]*16+[5]*4
        self.assertLess(sum(pilots),120)
        self.assertFalse(proceed(pilots))
        pilots[-1]=6
        self.assertTrue(proceed(pilots))
        row=[(a,3630) for a in pilots]
        self.assertEqual(choose(row),0)
        self.assertEqual(choose(erase(row,16)),4)
        self.assertRaises(ValueError,choose,[(a,WAIT) for a,b in erase(row,16)])

    def test_binding(self):
        def frame(j,x,last):
            return OBS.pack(stored("normal"),j,x,last).hex()
        frames=[[frame(i,7,WAIT),frame(i,7,3628)] for i in range(20)]
        rows,more=parse("normal",frames)
        self.assertTrue(more)
        self.assertEqual(choose(rows),4)
        self.assertEqual(sensitivity(rows),{"4":840})
        self.assertRaises(ValueError,parse,"inverted",frames)
        self.assertRaises(ValueError,parse,"normal",frames[::-1])
        for v in ([],[frame(0,6,3628)],[frame(0,7,B)]):
            changed=[[frames[0][0],*v]]+frames[1:]
            self.assertRaises(ValueError,parse,"normal",changed)

    def test_unknown(self):
        # Can stop now but some replacement would force continuation.
        rows=[(6,WAIT)]*15+[(5,WAIT)]*5
        self.assertFalse(proceed([a for a,b in rows]))
        self.assertIn("unknown",sensitivity(rows))
        self.assertEqual(sensitivity([(4,WAIT)]*OWNERS),{"0":840})
