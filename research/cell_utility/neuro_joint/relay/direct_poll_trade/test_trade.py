import unittest
from itertools import product
from .design import provisional,optimum,PRICE
from ..direct_poll_probe.logs import observe


def examples(conflict):
    v = {}
    for i in (0,1):
        for j in (0,1):
            k = j if conflict else j+2*i
            paid = 2+i
            v[i,j] = (i==1,[(("poll",0,2),[(0,0,0,0)],bytes([k])),
                        (("assign",0,j),[(0,paid,1,0),(25*j,paid,1,1)],None)])
    return v


def brute(worlds,bill,required):
    keys = sorted({t[0][-1] for mismatch,t in worlds.values()})
    candidates = []
    for actions in product((0,1),repeat=len(keys)):
        strategy = dict(zip(keys,actions,strict=True))
        for stop in (False,True):
            spent = gains = 0
            forced = set()
            shared = set()
            for (i,j),(mismatch,t) in worlds.items():
                obs = t[0][-1]
                g,b,r,_ = t[0][1][0] if stop else t[1][1][strategy[obs]]
                log = (b"" if stop else obs,b if bill else 0,r if bill else 0)
                if i==0:
                    shared.add(log)
                    spent += b+1+r
                    gains += g
                if mismatch and (1<<j)&required:
                    forced.add(log)
            if not forced&shared:
                candidates.append((gains-PRICE*spent,-spent))
    return max(candidates,default=None)


class Test(unittest.TestCase):
    def test_complete(self):
        for conflict,bill,rev in product((False,True),repeat=3):
            worlds = examples(conflict)
            tree = provisional(worlds,bill,rev)
            for k in range(4):
                best = brute(worlds,bill,k)
                solution = optimum(tree,k)
                self.assertEqual(best,solution[0] if solution else None)
                if solution:
                    for mismatch,t in worlds.values():
                        observe(t,table=solution[1])

    def test_invisible(self):
        worlds = examples(True)
        self.assertIsNone(optimum(provisional(worlds,False,False),3))
        self.assertIsNotNone(optimum(provisional(worlds,True,False),3))

    def test_cost_of_power(self):
        tree = provisional(examples(False),False,False)
        a = optimum(tree,0)[0]
        b = optimum(tree,3)[0]
        self.assertGreater(a[0],b[0])
        self.assertGreater(a[1],b[1])
