import unittest
from collections import Counter
import numpy as np
from .replay import BUDGETS,Block,totals,forecasts,charges,key,SIZE,WIDTH,PARTS


class Cap(unittest.TestCase):
    def test_budget(self):
        self.assertEqual(Counter(sum(bool(x) for x in q) for q in BUDGETS),{1:72,2:828,3:2024})
        self.assertEqual(len(set(key(i) for i in range(SIZE))),35088)
        for a,b,c in BUDGETS:
            if min(a,b,c)>0:
                self.assertTrue(all(q in SET for q in ((a,b,0),(a,0,c),(0,b,c))))

    def test_charge_and_zero(self):
        active={i:((0,b"x"),int(i<24)) for i in range(72)}
        log=totals()
        scene=Block(active,[range(i,i+24) for i in range(0,72,24)],log)
        output,_=forecasts(scene,(0,b"x"))
        bits=np.unpackbits(np.frombuffer(output,dtype=np.uint8),bitorder="little")
        cash=charges(dict(charges={PARTS[0]:log.tolist()},blocks=1),PARTS[0])
        self.assertEqual(len(output),WIDTH)
        for index in range(SIZE):
            arm,level,q,method=key(index)
            n=sum(q) if arm=="full" else sum(v>0 for v in q)
            y=q[0] if arm=="full" else int(q[0]>0)
            self.assertEqual(bits[index],int(n==y if method=="pure" else 5*y>n))
            self.assertEqual(cash[index,0],n)
            self.assertEqual(cash[index,5],0 if arm=="full" else n)

    def test_cold(self):
        scene=Block({},[[],[],[]],totals())
        self.assertEqual(forecasts(scene,(0,b"x")),(bytes(WIDTH),bytes(488)))


SET=set(BUDGETS)
