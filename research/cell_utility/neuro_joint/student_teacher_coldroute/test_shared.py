from itertools import product
from unittest import TestCase
import numpy as np
from .shared import shared
from .shared_solver import opt


class CrossOrder(TestCase):
    def test_conflict(self):
        gain=np.array([[[[5,1,0]]],[[[-1,2,9]]],[[[0,4,3]]]])
        bad=gain<0
        bad[1,0,0,1]=True
        code=np.array([[[0,1,4]],[[0,2,3]],[[1,2,3]]])
        kept,local,counts=shared(gain,bad,code)
        self.assertEqual(kept[:,0].tolist(),[1,9,3])
        self.assertEqual(local[:,0].tolist(),[6,9,7])
        self.assertEqual(counts.tolist(),[2])

    def test_brute_force(self):
        rng=np.random.default_rng(81289)
        for _ in range(100):
            sample=rng.integers(-60,180,size=(7,8))
            sizes=rng.integers(0,5,size=8)
            baseline=rng.integers(0,100,size=7)
            allowed=rng.integers(0,2,size=8).astype(bool)
            for cuts in ([slice(None)],[slice(3),slice(3,7)]):
                sides=[(sample[j],baseline[j]) for j in cuts]
                for rate in (0,5):
                    for paid in (False,True):
                        actual=opt(sides,allowed,sizes,rate,paid,4)
                        ids=[-1,*np.flatnonzero(allowed)]
                        best={}
                        for choice in product(ids,repeat=len(sides)):
                            total=wins=0
                            size=0 if max(choice)<0 else (3 if len(choice)==1 else 8)+sum(
                                sizes[i] for i in choice if i>=0)
                            for k,(a,b) in zip(choice,sides):
                                values=a[:,k] if k!=-1 else np.zeros(len(a),dtype=int)
                                v=values-rate*paid*size
                                total+=int(v.sum())
                                wins+=int((v>b).sum())
                            best[wins]=max(best.get(wins,total),total)
                        self.assertEqual(actual["best"][0],max(best.values()))
                        self.assertEqual(actual["most"][:2],[best[max(best)],max(best)])
                        if max(best)>=4:
                            self.assertEqual(actual["joint"][0],max(v for w,v in best.items() if w>=4))
                        else:
                            self.assertIsNone(actual["joint"])
