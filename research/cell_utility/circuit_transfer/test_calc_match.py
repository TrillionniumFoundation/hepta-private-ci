from fractions import Fraction as F
from itertools import product
import json
import os
from pathlib import Path
import unittest
import calc_match as c


class Match(unittest.TestCase):
    def test_grid(self):
        for n in range(65):
            for size in range(n+1):
                out = c.thin(list(range(n)),size)
                self.assertEqual(len(set(out)),size)
                self.assertEqual(out,sorted(out))
        self.assertEqual(c.thin(range(12),4),[1,4,7,10])
        self.assertEqual(c.thin(range(10),10),list(range(10)))

    def test_raw(self):
        pool = [[1,None,None,2],[None,1,2,3],[1,2,3,4]]
        raw,controlled,common = c.libraries(pool)
        self.assertEqual(raw[4],[0,1,2])
        self.assertEqual(raw[0],[0,2])
        self.assertEqual(set(map(len,controlled)),{2})
        self.assertEqual(common,[[2]]*8)

    def test_exact_uniform(self):
        for pool in ([[1,None,None,1],[None,None,None,1],[None,1,1,None]],
                     [[None]*4,[1]*4,[1]*4],[[None]*4 for _ in range(3)]):
            order = [1,0,2]
            mass,empty = c.law(order,pool)
            exact = c.Counter()
            for state in product(range(4),repeat=3):
                picked = next(((j,state[j]) for j in order if pool[j][state[j]]),None)
                exact[picked] += F(1,64)
            computed = c.Counter({(j,k):v for j,k,v in mass})
            computed[None] = empty
            self.assertEqual(computed,exact)

    def test_tie(self):
        rows = [[(1,1,0,1)]*24 for _ in range(c.N)]
        for j in range(4):
            rows[j][j] = (1,1,1,1)
        rows[0][4] = rows[4][4] = (1,1,1,1)
        r = c.layer(rows)["requested"]
        self.assertEqual(r["best_fixed"],[0,1,2,3])
        self.assertFalse(r["passed"])


    def test_result(self):
        data = json.loads((c.p.HERE/"calc_match.json").read_bytes())
        self.assertEqual([z["ok"] for z in data["lessons"]],[257,471,398,632])
        self.assertTrue(all(sum(r.values())==c.N for r in data["lessons"]))
        self.assertEqual(len({b["predictions"] for b in data["batches"]}),8)
        for b in data["batches"]:
            self.assertTrue(b["common"]<=b["thinned"]==min(b["eligible"])<=b["before"])
        for name,primary,baseline in zip(c.PANELS,[35,24,37],[40,40,37]):
            row = data["panels"][name]
            self.assertEqual(row["scores"]["rotate0"][2],primary)
            self.assertEqual(row["scores"]["fixed0"][2],baseline)
            self.assertFalse(row["passed"])
            for i,(a,b,owners) in enumerate(row["rotate_minus_fixed"]):
                self.assertEqual(a-b,sum(owners))
                self.assertEqual(a-b,primary-row["scores"]["fixed%d"%i][2])
        self.assertEqual(data["uniform"][2],"8168119573/268435456")
        self.assertFalse(data["passed"] or data["production"])

    @unittest.skipUnless(os.getenv("ARITHMETIC_ROOT") and os.getenv("CALC_SEALS"),"public source files")
    def test_full(self):
        out = c.replay(Path(os.environ["ARITHMETIC_ROOT"]),Path(os.environ["CALC_SEALS"]))
        self.assertEqual((c.p.canonical(out)+"\n").encode(),(c.p.HERE/"calc_match.json").read_bytes())


if __name__=="__main__":
    unittest.main()
