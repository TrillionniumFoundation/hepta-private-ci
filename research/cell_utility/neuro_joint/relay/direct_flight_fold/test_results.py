import json
from unittest import TestCase
from .run import HERE,CUBE,games,lock,digest
from .core import edges,DENOM,KEYS,REPEATS


class Recorded(TestCase):
    def test_scores(self):
        d = json.loads((HERE/"results.json").read_bytes())
        raw = json.loads((CUBE/"results.json").read_bytes())
        self.assertEqual(d["source"],lock())
        self.assertEqual(d["prior"],digest(raw))
        self.assertEqual(d["denominator"],DENOM)
        table,totals = {},{}
        for (r,j,method,metric),values in games(raw):
            out = list(edges(values))
            self.assertTrue(all(x%8==0 for x in out))
            self.assertEqual(sum(out),DENOM*values[-1])
            key = "/".join((r,method,metric))
            table[key+"/"+str(j)] = out
            if j:
                a = totals.setdefault(key,[0]*8)
                totals[key] = [u+v for u,v in zip(a,out,strict=True)]
        self.assertEqual(len(table),272)
        self.assertEqual(d["records"],digest(table))
        self.assertEqual(d["totals"],totals)

    def test_phases(self):
        for i,k in enumerate(("time.json","time_repeat.json")):
            data = json.loads((HERE/k).read_bytes())
            self.assertEqual(data["order"],i)
            self.assertEqual(set(data["counters"]),set(KEYS))
            for phases in data["counters"].values():
                self.assertEqual(len(phases),4)
                for pair in phases:
                    for total,med,high in pair:
                        self.assertTrue(total>=high>=med>=0)
            self.assertEqual(REPEATS,256)
