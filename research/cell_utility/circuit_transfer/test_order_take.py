from collections import Counter
from fractions import Fraction as F
from itertools import product
import json
import os
from pathlib import Path
import unittest
import order_take as q

R = json.loads(Path(__file__).with_name("order_take.json").read_bytes())
ARGS = [os.getenv(k) for k in ("ORDER_ARCHIVE","ORDER_TELE")]


def votes(y,_,arm):
    if len(y)>=4:
        return Counter({"":1}),1
    if not y:
        return Counter({"a":2,"b":1}),3
    return Counter({"":1,"a":2,"b":4 if y[-1]=="b" else 1}),7 if y[-1]=="b" else 4


class Take(unittest.TestCase):
    def test_oracle(self):
        for d in range(5):
            for prefix in product("ab",repeat=d):
                answers = []
                for n in range(5-d):
                    for y in product("ab",repeat=n):
                        mass = F(1)
                        for j,z in enumerate(y+("",)):
                            table,count = votes(prefix+y[:j],0,None)
                            mass *= F(table[z],count)
                        answers.append((-mass,n,y))
                m,_,best = min(answers)
                self.assertEqual(q.handoff(votes,0,prefix),(best,-m))

    def test_unsupported(self):
        self.assertEqual(q.prefix_mass(votes,0,("z",)),0)
        self.assertGreater(q.handoff(votes,0,("z",))[1],0)
        self.assertEqual(q.handoff(lambda *x:(Counter({"a":1}),1),0,()),(None,0))

    def test_unchanged(self):
        answer,p = q.handoff(votes,0,())
        for d in range(len(answer)):
            y = answer[:d]
            tail,m = q.handoff(votes,0,y)
            self.assertEqual((tail,m*q.prefix_mass(votes,0,y)),(answer[d:],p))
        with self.assertRaises(ValueError):
            q.inspect((("a","b"),F(1),F(1)),(("c",),F(1),F(1)),("a","b"),1)

    def test_totals(self):
        self.assertEqual(q.combine(R["folds"].values()),R["summary"])
        self.assertFalse(R["passed"] or R["live"])
        for v in R["summary"].values():
            for d,models in v.items():
                a,b,c = models["local"],models["shared"],models["diff"]
                for x in (a,b):
                    self.assertEqual(x[1],x[0]*int(d))
                    self.assertEqual(x[6],0)
                    self.assertEqual(x[4],x[3]+x[5])
                    self.assertEqual(sum(x[12:15]),x[0])
                    self.assertEqual(x[5],x[16])
                    self.assertLessEqual(x[4],x[7])
                self.assertEqual(a[4]+c[0]-c[1],b[4])
                self.assertEqual(a[7]+c[2]-c[3],b[7])
                self.assertEqual(a[0]-a[4]-c[0],c[5])
        self.assertEqual(R["summary"]["all"]["1"]["shared"][:8],[756,756,4445,95,98,3,0,672])
        self.assertEqual(R["summary"]["unseen"]["1"]["diff"][:4],[0,2,2,0])

    @unittest.skipUnless(all(ARGS),"original simulated trajectories")
    def test_archives(self):
        self.assertEqual(q.report(*map(Path,ARGS)),R)


if __name__=="__main__":
    unittest.main()
