from collections import Counter
from fractions import Fraction as Q
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import swap_fit as f
import swap_paths as p
import swap_score as s
import swap_ceiling as c


def read(name):
    return json.loads((s.HERE/("swap_"+name+".json")).read_bytes())


class Swaps(unittest.TestCase):
    def test_space(self):
        self.assertEqual(len(f.GRAPHS),9)
        self.assertEqual(len(set(f.GRAPHS)),9)
        for g in f.GRAPHS:
            self.assertTrue(all(i!=j for i,j in enumerate(g)))
            self.assertEqual(sorted(g),list(f.V))

    def test_increasing(self):
        changed = swaps = 0
        for entry in read("lock"):
            scores = [[[Q(x) for x in row] for row in m] for m in entry["scores"]]
            blind = [[sum(scores[k][i][j] for k in f.V) for j in f.V] for i in f.V]
            for state,pay in enumerate(scores+[blind]):
                for j,g in enumerate(f.GRAPHS):
                    path = f.converge(pay,g)
                    self.assertEqual(entry["paths"][state][j],[f.ordinal(k) for k in path])
                    self.assertFalse(list(f.possible(pay,path[-1])))
                    for a,b in zip(path,path[1:]):
                        self.assertEqual(sum(i!=j for i,j in zip(a,b)),2)
                        self.assertGreater(f.total(pay,b),f.total(pay,a))
                        self.assertTrue(all(pay[i][b[i]]>=pay[i][a[i]] for i in f.V))
                    if state<4:
                        changed += int(len(path)>1)
                        swaps += len(path)-1
        self.assertEqual((changed,swaps),(102,134))

    def test_finite_bound(self):
        info = read("paths")
        self.assertEqual(json.loads(json.dumps(p.run())),info)
        self.assertEqual(info["dominated"],22662)
        self.assertEqual(info["stable"],99960)
        self.assertEqual(info["profiles"],13**4)
        for t in info["lengths"]:
            self.assertEqual(sum(t.values()),257049)
            self.assertEqual(max(map(int,t)),4)
        pay,a,b = info["witness"]
        self.assertFalse(list(f.possible(pay,tuple(a))))
        self.assertTrue(p.better(pay,a,b))

    def test_scope(self):
        v = read("score")
        self.assertFalse(v["production"] or v["passed"])
        self.assertEqual(s.summary(v["test"]),v["groups"])
        self.assertEqual(sum(r["passed"] for r in v["groups"]),0)
        self.assertEqual(sum(r["positive"] for r in v["groups"]),19)
        self.assertEqual(sum(r["negative"] for r in v["groups"]),31)
        self.assertEqual(sum(r["steps"] for r in v["test"].values()),49163)
        self.assertEqual(sum(r["n"] for r in v["test"].values()),3648)
        self.assertTrue(all(r["values"][k][2]==0 for r in v["test"].values() for k in s.TAGS))
        self.assertEqual(v["structure"]["in_degree"]["swap"],[216,0,0])
        self.assertEqual(v["structure"]["cached"]["swap"],[0,0,25,0,29])

    def test_reversals(self):
        cases = read("ceiling")
        aggregate = Counter()
        for k,row in cases["panels"]["test"].items():
            aggregate.update(row["changes"])
            order = [Q(row["levels"][key]) for key in c.TERMS[:5]]
            self.assertEqual(order,sorted(order,reverse=True))
        self.assertEqual([aggregate[x] for x in ("swaps","confirmed","harm","negative")],
                         [536,86,366,239])

    @unittest.skipUnless(os.getenv("SHOW80"),"requires projected public data")
    def test_recompute(self):
        with TemporaryDirectory() as cache:
            self.assertEqual(s.run(Path(os.environ["SHOW80"]),Path(cache)),read("score"))
            self.assertEqual(c.run(Path(cache)),read("ceiling"))


if __name__=="__main__":
    unittest.main()
