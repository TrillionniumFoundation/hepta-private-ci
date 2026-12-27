from collections import Counter
from fractions import Fraction as F
from itertools import product
import json
import os
from pathlib import Path
import unittest

import order_path as p
import order_stop as s

ARGS = [os.environ.get(k) for k in ("ORDER_ARCHIVE","ORDER_TELE")]


def data(name):
    return json.loads(Path(__file__).with_name("order_"+name+".json").read_bytes())


def example(seq):
    return s.u.Record(0,"group",0,3,frozenset(),tuple(seq),tuple(range(2,len(seq)+2)))


class Terminal(unittest.TestCase):
    def test_no_future(self):
        row = example("baa")
        targets = list(s.lessons(row,True))
        self.assertEqual(targets,[((),3,"b"),(("b",),2,"a"),(("b","a"),3,"a"),(("b","a","a"),4,"")])
        self.assertEqual(s.generate(lambda *v:"a",0,(1,0,1),3),(("a","a","a"),False))
        panel = s.open_loop([example("aaa")],lambda *v:"a",(1,0,1),3)
        self.assertEqual([panel[i] for i in (1,2,7,8)],[0,0,0,0])

    def test_maximum(self):
        bank = [example(q) for q in ("aab","aa","bb","baa","ab","aab","ba")]
        lookup = p.edges(s.fit(bank,False))
        for arm in s.ARMS:
            for cue in (0,3):
                candidates = []
                for n in range(6):
                    for q in product("ab",repeat=n):
                        score = F(1)
                        for i,v in enumerate(q+(s.STOP,)):
                            a,b = lookup(q[:i],cue,arm)
                            score *= F(a[v],b)
                        if score:
                            candidates.append((-score,n,q))
                    actual = p.solve(lookup,cue,arm,n)
                    if candidates:
                        self.assertEqual(actual[:3],(min(candidates)[2],True,-min(candidates)[0]))
                    else:
                        self.assertFalse(actual[1])
                self.assertEqual(p.solve(lookup,cue,arm,None)[:3],p.solve(lookup,cue,arm,5)[:3])
        cycle = lambda *_:(Counter({"a":1}),1)
        self.assertEqual(p.solve(cycle,0,(2,0,1),None)[:3],((),False,0))

    def test_totals(self):
        a,b = data("stop"),data("path")
        self.assertEqual(s.aggregate(a["folds"]),a["summary"])
        self.assertEqual(p.summary(b["folds"]),b["combined"])
        self.assertEqual(a["summary"]["combined"][s.MAIN]["autonomous"][1],0)
        self.assertEqual(b["combined"][s.MAIN]["full"][1],12)
        for name,fold in b["folds"].items():
            for k,r in fold.items():
                self.assertEqual(r["full"][0],a["folds"][name]["scores"][k]["autonomous"][0])
                self.assertEqual(r["full"][11],r["limited"][11])
                self.assertLessEqual(r["full"][1],r["full"][2])

    @unittest.skipUnless(all(ARGS),"public simulation data")
    def test_replay(self):
        self.assertEqual(s.report(*map(Path,ARGS)),data("stop"))
        self.assertEqual(p.report(*map(Path,ARGS)),data("path"))


if __name__=="__main__":
    unittest.main()
