from fractions import Fraction as F
from itertools import product,combinations
from pathlib import Path
import json
import os
import unittest
import order_blend as b

R = json.loads(Path(__file__).with_name("order_blend.json").read_bytes())
ARGS = [os.getenv(k) for k in ("ORDER_ARCHIVE","ORDER_TELE")]


def record(y,i):
    return b.u.Record(0,"g",0,i,frozenset(),y,(i,)*len(y))


class Blend(unittest.TestCase):
    def test_languages(self):
        possible = list(product("ab",repeat=2))+[tuple("aba"),tuple("bab")]
        for bank in combinations(possible,3):
            support = b.r.b.Support(bank)
            rows = [record(y,i%2) for i,y in enumerate(bank)]
            raw = b.f.p.edges(b.f.s.fit(rows,False))
            mixed,one = (b.blend(raw,k) for k in ("quarter","one"))
            for n in range(2,5):
                for y in product("ab",repeat=n):
                    for q in range(3):
                        for law in (mixed,one):
                            ok = b.r.inspect(law,q,y,support.seen.keys())==4
                            self.assertEqual(ok,bool(support.score(y)[4]))
                        prefix = y[:1]
                        (p,d),(s,e),(m,g) = (law(prefix,q,b.f.ARM) for law in (raw,one,mixed))
                        self.assertEqual(sum(m.values()),g)
                        for z in s:
                            self.assertEqual(F(m[z],g),(3*F(p[z],d)+F(s[z],e))/4)

    def test_noncopy(self):
        train = [record(tuple(w),0) for w in ("ab","bc")]
        stats = b.make(train)(record(tuple("abc"),0))
        self.assertEqual(stats["old"][11],0)
        self.assertEqual(stats["quarter"][10:13],[1,1,1])
        self.assertEqual(stats["quarter"][20],1)

    def test_output(self):
        self.assertEqual(b.combine(R["folds"].values()),R["summary"])
        origin = json.loads(Path(__file__).with_name("order_novel.json").read_bytes())
        for key,panel in R["folds"].items():
            for g,results in panel.items():
                for bank in b.BANKS:
                    n = origin["folds"][key][g]["support"][bank]
                    for kind in ("one","quarter"):
                        v = results[bank+"/"+kind]
                        self.assertEqual(v[11:13],[n[4],n[4]-n[1]])
                        self.assertTrue(all(x<=y for x,y in zip(v[6:11],v[1:6],strict=True)))
        self.assertFalse(R["passed"] or R["live"])
        self.assertEqual(R["summary"]["unseen"]["shared/quarter"][:13],
                         [213,4,6,14,25,30,0,0,0,0,0,88,42])

    @unittest.skipUnless(all(ARGS),"original simulated trajectories")
    def test_archives(self):
        self.assertEqual(b.report(*map(Path,ARGS)),R)


if __name__=="__main__":
    unittest.main()
