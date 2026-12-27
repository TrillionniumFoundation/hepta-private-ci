import json
from itertools import combinations,permutations
from pathlib import Path
import unittest

import order_graph as ref
import order_scale as m
import order_scale_run as r

DATA = json.loads(Path(__file__).with_name("order_scale.json").read_bytes())


def encode(w,n=4):
    return tuple(sum(1<<j for a,j in w if a==i) for i in range(n))


class TestScale(unittest.TestCase):
    def test_base(self):
        self.assertEqual({encode(w) for w in ref.relations()},set(m.all_orders(4)))
        for n,total in ((2,3),(3,19),(4,219),(5,4231),(6,130023)):
            worlds = list(m.all_orders(n))
            self.assertEqual(len(set(worlds)),total)
            self.assertEqual(len(worlds),total)
        for n in (4,5):
            self.assertEqual(r.panel(m.all_orders(n),True),DATA["exact"][str(n)])

    def test_first_only(self):
        obs = {}
        for w in ref.relations():
            first = frozenset(ref.observe_pair(w,p,False) for p in ref.PAIRS)
            def after(ask):
                seen = first.union(ref.observe_pair(w,p,True) for p in ask)
                return ref.possible(seen)
            instructions,order = m.schedule(encode(w))
            self.assertEqual(obs.setdefault(first,(instructions,order)),(instructions,order))
            self.assertTrue(ref.respects(order,after(instructions)))
            cnt = next(n for n in range(7) if any(ref.sort(ref.ALL,after(q))
                       for q in combinations(ref.PAIRS,n)))
            self.assertEqual(cnt,len(instructions))
            self.assertEqual(m.fixed(encode(w)),next(n for n in range(7)
                             if ref.sort(ref.ALL,after(ref.PAIRS[:n]))))
            for a in permutations(ref.ALL):
                self.assertEqual(m.legal(a,encode(w)),ref.respects(a,w))

    def test_families(self):
        for n in range(3,65):
            nested = m.nested(n)
            plan = tuple(t for j in range(n//2) for t in (n-1-j,j))
            if n%2:
                plan += (n//2,)
            self.assertTrue(m.legal(plan,nested))
            self.assertEqual(len(m.targets(plan,nested)),(n-1)**2//4)
            if n<=16:
                self.assertEqual(DATA["families"][str(n)],[n//3,(n-1)**2//4])

    def test_arithmetic(self):
        self.assertEqual(sum(e["count"] for e in DATA["sampled"].values()),3840)
        for p in DATA["exact"].values():
            for key,value in p.items():
                if key!="count":
                    hist = value["hist"]
                    self.assertEqual(sum(hist.values()),p["count"])
                    self.assertEqual(sum(int(q)*count for q,count in hist.items()),value["total"])
                    self.assertEqual(max(map(int,hist)),value["max"])
            self.assertEqual(p["before"]["total"]-p["extra"]["total"],p["short"]["total"])
        six = DATA["exact"]["6"]
        self.assertEqual([six[key]["total"] for key in ("minimum","short","greedy","popular")],
                         [97630,125391,112239,113118])


if __name__=="__main__":
    unittest.main()
