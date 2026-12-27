from itertools import combinations,product
import json
import os
from pathlib import Path
import unittest
import order_lazy as q

a,F = q.a,q.F
ARGS = [os.environ.get(k) for k in ("ORDER_ARCHIVE","ORDER_TELE")]
R = json.loads(Path(__file__).with_name("order_lazy.json").read_bytes())


def bid(x,k):
    return a.Bid(F(x),((k,1),) if x else ())


class Skip(unittest.TestCase):
    def test_sizes(self):
        xs = [frozenset(combo) for k in range(5) for combo in combinations(range(4),k)]
        for x,y in product(xs,repeat=2):
            v = F(len(x&y),len(x|y)) if x or y else F(0)
            self.assertLessEqual(v,q.bound(len(x),[len(y)]))
        self.assertEqual(q.bound(5,[]),0)

    def test_exhaustive(self):
        empty = bid(0,"x")
        cases = [empty,bid(1,"x"),bid(1,"z"),bid("2/3","a"),bid("2/3","z"),
                 a.Bid(F(1),(("x",1),("z",1)))]
        for p,r in product(cases,repeat=2):
            for t,u in product([F(0),F(1,2),F(2,3),F(1)],repeat=2):
                for local in ("x","y"):
                    known = [p]
                    own = bid(t,local)
                    answer,sure = q.certain(local,own,known,[u])
                    variants = [v for v in cases if v.value<=u]+[bid(u,z) for z in ("x","y","z")]
                    outcomes = {a.policies(local,own,known+[v])[0]["clean"] for v in variants}
                    self.assertEqual(sure,outcomes=={answer})
                    if r.value<=u:
                        q.compare(local,own,{0:p,1:r},{0:F(1),1:u},"z")

    def test_ties(self):
        own = bid(0,"x")
        self.assertFalse(q.certain("x",own,[bid(1,"y")],[F(1)])[1])
        self.assertTrue(q.certain("x",own,[bid(1,"x")],[F(1)])[1])
        self.assertTrue(q.certain("x",own,[bid(1,"y"),bid(1,"a")],[F(1)])[1])
        self.assertEqual(q.lazy("x",own,{0:F(1),1:F(1)},lambda k:bid(1,"z"),1),("x",1,False))

    def test_results(self):
        rows = list(R["folds"].values())
        self.assertEqual(R["total"],q.gather([v["all"] for v in rows]))
        self.assertEqual(R["dropped"],q.gather([w for r in rows for k,w in r.items() if k!="all"]))
        self.assertEqual(R["total"][:8],[756,1641,633,584,466,450,122,82])
        for r in (R["total"],R["dropped"]):
            self.assertEqual(r[11],r[6]+r[12]-r[13])
            self.assertLessEqual(r[8],r[4])
        self.assertEqual(q.gather(list(R["metadata"].values())),[57,1052,156,2860])

    @unittest.skipUnless(all(ARGS),"original simulated trajectories")
    def test_archives(self):
        self.assertEqual(q.report(*map(Path,ARGS)),R)


if __name__=="__main__":
    unittest.main()
