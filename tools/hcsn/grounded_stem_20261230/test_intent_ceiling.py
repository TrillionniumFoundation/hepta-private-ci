from collections import Counter
from itertools import product
from unittest import TestCase
import numpy as np
from . import intent_ceiling as b


class Bounds(TestCase):
    def test_enumeration(self):
        rng=np.random.default_rng(4546)
        for _ in range(60):
            groups={i:Counter({k:int(rng.integers(0,5)) for k in (-1,0,1,2)}) for i in range(5)}
            choices=[]
            for labels in product((-1,0,1,2),repeat=5):
                cost=sum(groups[i][-1] for i,j in enumerate(labels) if j!=-1)
                good=sum(groups[i][j] for i,j in enumerate(labels) if j!=-1)
                choices.append((cost,good))
            for budget in (0,1,5,30):
                result=b.envelope(groups,budget)
                self.assertEqual(result["zero"],max(v for w,v in choices if w==0))
                self.assertEqual(result["at50"],max(v for w,v in choices if w<=budget))
                self.assertEqual(result["any"],max(v for _,v in choices))

    def test_grid(self):
        rng=np.random.default_rng(41117)
        for _ in range(15):
            h=rng.integers(-1,15,size=200)
            v=h-rng.integers(0,15,size=200)
            t=rng.integers(0,5,size=200)
            y=rng.integers(-1,5,size=200)
            r=b.frontier(list(zip(t,h,v)),y)
            rows=set()
            for a,z in product(range(1,17),repeat=2):
                keep=(h>=a)&(h-v>=z)
                rows.add((int((keep&(y==-1)).sum()),int((keep&(t==y)).sum())))
            self.assertEqual(len(rows),r["pairs"])
            self.assertEqual(r["pareto"],sorted((f,u) for f,u in rows if not
                  any(a<=f and b>=u and (a,b)!=(f,u) for a,b in rows)))

    def test_zero_signal(self):
        mixed={():Counter({-1:709,17:30,71:21})}
        self.assertEqual(b.envelope(mixed)["at50"],0)
        self.assertEqual(b.envelope(mixed,709)["at50"],30)
