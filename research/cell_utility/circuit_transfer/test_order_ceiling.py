from itertools import combinations,permutations
import json
import os
from pathlib import Path
import unittest

import order_ceiling as o
import order_coherent as f
import order_linear as l
import order_telecom as t
import order_tele_fixed as fixed


def load(name):
    return json.loads(Path(__file__).with_name("order_"+name+".json").read_bytes())


A = os.environ.get("ORDER_ARCHIVE")
B = os.environ.get("ORDER_TELE")


def possible(samples,kind):
    rules = {}
    if kind=="transition":
        for p in (-1,0,1,2):
            if not any(all(y==next(v for v in rank if v in left) for sample in samples
                           for left,last,y in o.steps(sample) if last==p)
                       for rank in permutations((0,1,2))):
                return False
        return True
    for path in samples:
        for i,y in enumerate(path):
            left = tuple(sorted(path[i:]))
            prev = path[i-1] if i else -1
            key = {"conditional":(left,prev),"remaining":left,
                   "full":(tuple(sorted(path)),i)}[kind]
            if rules.setdefault(key,y)!=y:
                return False
    return True


class Limit(unittest.TestCase):
    def test_small(self):
        tests = ([(0,1,2),(1,0,2),(0,1,2),(0,2,1),(1,1,0,1)],
                 [(0,0,1,0),(1,1,0,0),(2,2,1,2),(1,0,2,0),(2,0,1,0),(0,2,1,0)])
        for test in tests:
            for kind in o.MODES:
                v = max(n for n in range(len(test)+1)
                        if any(possible(s,kind) for s in combinations(test,n)))
                self.assertEqual(v,o.bound(test,kind)[0])
                self.assertEqual(v,f.fast(test,kind)[0])
                if kind!="full":
                    self.assertEqual(v,l.independently(test,kind))

    def test_joint(self):
        expected = load("linear")
        first,last = load("ceiling"),load("coherent")
        cases = {**first,**last}
        self.assertEqual(set(cases),set(expected))
        folds = {**load("repeat")["folds"],**load("telecom")["folds"]}
        for key,info in cases.items():
            v = {name:s[0] for name,s in info["bounds"].items()}
            self.assertEqual(v,expected[key])
            for m,r in folds[key]["model"].items():
                self.assertEqual(r["all"][0],info["cases"])
                self.assertLessEqual(r["all"][1],v["transition" if m=="transition" else "conditional"]
                                     if m!="memorize" else v["full"])
        for data,target in ((first,[162,162,161,143]),(last,[533,493,453,262])):
            self.assertEqual([sum(s["bounds"][k][0] for s in data.values()) for k in o.MODES],target)

    def test_tele(self):
        a = load("telecom")
        self.assertEqual(a["summary"],t.overview(a["folds"]))
        self.assertEqual(a["summary"]["both"]["models"]["transition"]["all"],[585,231,564,2126,4243])
        self.assertEqual(a["meta"]["additional_types"],12)
        self.assertEqual(a["summary"]["both"]["edges"],[11,70,27,-22,9])
        tight = load("tele_fixed")
        self.assertEqual(tight["total"]["transition"],[548,220,548,2053,3947])
        for label,row in tight["total"].items():
            self.assertEqual(t.reduce_rows(r[label] for r in tight["folds"].values()),row)
        clock = load("telecom_clock")
        for label,row in clock["total"].items():
            self.assertEqual(t.reduce_rows(r[label] for r in clock["cpu_ns"].values()),row)

    @unittest.skipUnless(A and B,"original archives")
    def test_replay(self):
        self.assertEqual(o.review(Path(A)),load("ceiling"))
        self.assertEqual(t.report(Path(B))[0],load("telecom"))
        self.assertEqual(f.detail(Path(B)),load("coherent"))
        self.assertEqual(l.review(Path(A),Path(B)),load("linear"))
        self.assertEqual(fixed.review(Path(B)),load("tele_fixed"))


if __name__=="__main__":
    unittest.main()
