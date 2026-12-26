from fractions import Fraction as F
import json
import unittest
from .changes1653 import HERE,S,interval,latency


class Check(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r=json.loads((HERE/"changes1653.json").read_bytes())

    def test_interval(self):
        row=[0,S,0,S,0]
        a,b,t=interval(dict(t="0",shards=[row]*4))
        self.assertTrue(a<=-F(1,100)<=b)
        self.assertEqual(b-a,F(601,100*S))
        for bad in ([0,S,S,S,0],[0,S,0,0,0],[0,S,0,S,9],[0,0,0,S,0]):
            with self.assertRaises(ValueError):
                interval(dict(t="0",shards=[bad]*4))
        p=self.r["prices"]
        self.assertEqual(p["thresholds"],56)
        self.assertLess(F(p["upper_vs_stop"]),-F(3,100))

    def test_counts(self):
        rows=[r for repo in ["chain","hepta"] for r in self.r[repo].values()]
        self.assertEqual([sum(v.get(k,0) for v in rows) for k in
                          ("read","bytes","json","invalid_json")],[1067,12368948,618,1])
        s=self.r["stability"]
        self.assertEqual(s["donor_recipient"],[[3,0]])
        self.assertEqual(s["fully_preserved"],133)
        self.assertEqual(self.r["talk"]["above_55"],0)
        self.assertEqual(self.r["runtime"]["improved"],0)

    def test_costs(self):
        series=list(range(15,30))
        tiny=dict(development=4608,runs=15,warmups=2)
        names=("native_one","numpy_one","native_ready","numpy_batch")
        tiny["per_pass_ns"]={k:{"wall":series[::-1]} for k in names}
        tiny["per_word_ns"]={k:{"wall":[x/4608 for x in (16.4,22,27.6)]} for k in names}
        self.assertEqual(latency(tiny)["prepared_over_batch"],1)
        tiny["per_word_ns"]["native_one"]["wall"][2]=0
        with self.assertRaises(ValueError):
            latency(tiny)

    def test_outage(self):
        rows=self.r["outage"]["records"]
        self.assertEqual(len(rows),9)
        self.assertEqual(rows[-1]["reservation"]["count"],2401)
        self.assertEqual(F(rows[3]["ordinary_worst"]),0)
        self.assertGreater(F(rows[1]["randomized"]),0)
        for b,row in enumerate(rows):
            self.assertEqual(b,row["budget"])
            a,c,d=map(F,(row["ordinary_worst"],row["protected"],row["randomized"]))
            self.assertTrue(0<=a<=c<=d)
            self.assertEqual(d,F(row["certificate"]["value"])/2**48)
            if b>=3:
                self.assertEqual(c,F(rows[-1]["randomized"]))
            if b>=5:
                self.assertLess(250*d,F(row["uninterrupted"]))
