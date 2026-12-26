from fractions import Fraction as F
from itertools import combinations
import json
import os
from pathlib import Path
from statistics import median
import unittest

import numpy as np

import anchor_score as q


def read(name):
    return json.loads((q.a.HERE/name).read_bytes())


class Validation(unittest.TestCase):
    def test_both_orders(self):
        rows = q.fresh()
        self.assertEqual(len(rows),96)
        self.assertEqual(len({q.s.canonical(r.text)[0] for r in rows}),48)
        for t in rows:
            line,bit = q.s.canonical(t.text)
            self.assertEqual(t.order,bit)
            self.assertEqual(q.s.canonical(line),(line,0))

    def test_omit(self):
        results = read("anchor_scores.json")
        for kind,methods in results["models"].items():
            for name,rec in methods.items():
                self.assertEqual(rec["hash"],q.choice()[kind][name]["hash"])
                for p in (rec["fresh"],rec["original"],rec["phrasing"],*rec["fresh"]["parts"]):
                    f = np.array(p["families"])
                    np.testing.assert_equal(f.sum(0),p["counts"])
                    self.assertEqual(sum(p["counts"])*2,p["accepted"])
                    h,w,u = f.T
                    score = h-9*w-8*u
                    small = min(sum(score)-score[i]-score[j] for i,j in combinations(range(len(f)),2))
                    self.assertEqual(F(p["worst"][2]),F(int(small),160*(len(f)-2)))
                    self.assertEqual(F(p["gain"]["18"]),F(int((h-4*w-3*u).sum()),80*len(f)))
                self.assertEqual(len(rec["sources"]),6)
        self.assertFalse(results["gates"]["robust"])

    def test_clock(self):
        for record in read("anchor_times.json").values():
            self.assertEqual(len(record["rows"]),9)
            for model in ("direct","bp"):
                for i in range(2):
                    t = record["rows"]
                    self.assertEqual(record["summary"][model][i],[
                        median(r[model][i] for r in t),median(r[model][i]+r["common"][i] for r in t),
                        sum(r[model][i]<r["bp"][i] for r in t)])

    @unittest.skipUnless(os.environ.get("TINY"),"fixed model absent")
    def test_full(self):
        self.assertEqual(q.verify(Path(os.environ["TINY"])),read("anchor_scores.json"))
