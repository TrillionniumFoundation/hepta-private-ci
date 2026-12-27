import json
from itertools import product
from pathlib import Path
import unittest

import arrival_wait as w


def count(v):
    def covers(i,j):
        return all(a<=b for a,b in zip(v[i],v[j]))
    if not covers(0,7):
        return 0
    total = 0
    for active in range(8):
        if any(not (covers(0,k&active) and covers(k&active,7)) for k in (1,2,4)):
            continue
        ways = 1
        for x,y in ((1,2),(1,4),(2,4)):
            ways *= sum(covers(x&active,t) and covers(y&active,t) and covers(t,7)
                        for t in (0,x,y,x|y))
        total += ways
    return total


class Admission(unittest.TestCase):
    def test_counts(self):
        self.assertEqual(len(w.choices(True)),512)
        self.assertEqual(len(w.choices(False)),27)
        self.assertEqual(w.EDGES[:3],((0,1),(0,2),(0,4)))
        for bits in product((0,1),repeat=8):
            values = [[b] for b in bits]
            self.assertEqual(count(values),w.decide(values,True)["feasible"])

    def test_boundary(self):
        self.assertFalse(w.single(4,0))
        self.assertTrue(w.single(5,0))
        self.assertFalse(w.single(0,0))
        with self.assertRaises(ValueError):
            w.single(2048,2049)
        with self.assertRaises(ValueError):
            w.readout(b"",4)

    def test_infeasible_parent(self):
        values = [[1]]+[[0] for _ in range(7)]
        self.assertEqual(w.decide(values,True)["feasible"],0)
        self.assertEqual(w.decide(values,False)["feasible"],27)

    def test_report(self):
        data = json.loads(Path(__file__).with_name("arrival_wait.json").read_bytes())
        for key,item in data.items():
            dim = int(key)
            v = item["counts"]
            self.assertEqual(w.decide(v,False),item["nonempty"])
            self.assertEqual(w.decide(v,True),item["including_start"])
            self.assertEqual(count(v),10)
            self.assertEqual(v[2][-5],457)
            self.assertEqual(v[7][-5],455)
            self.assertLess(v[4][-4],v[0][-4])
            for trial in item["held"]:
                for k in ("wait","full"):
                    obs = trial[k]
                    self.assertEqual(obs["changed"]+obs["unchanged"],12)
                    self.assertEqual(obs["tested"],obs["changed"]*dim)
                    cells = [p for *_,pairs in obs["edges"] for p in pairs]
                    self.assertEqual(sum(w.single(*p) for p in cells),obs["passes"])
                    self.assertEqual(sum(a<b for a,b in cells),obs["declines"])
                    self.assertEqual(min([0]+[a-b for a,b in cells]),obs["worst"])


if __name__=="__main__":
    unittest.main()
