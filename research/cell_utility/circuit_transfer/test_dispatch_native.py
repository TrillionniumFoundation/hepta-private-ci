from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import random
import unittest

import dispatch_native as d
from dispatch_native import HERE,w


class Oracle:
    def call(self,packet,cap):
        return d.integer(packet,cap)


class NativePolicy(unittest.TestCase):
    def setUp(self):
        self.report = json.loads((HERE/"dispatch_native.json").read_bytes())
        self.plan = json.loads((HERE/"dispatch_lock.json").read_bytes())

    def test_protocol(self):
        self.assertEqual(d.protocol(Oracle()),self.report["tests"])
        self.assertEqual(self.report["tests"]["tie"]["ambiguous"],1)
        self.assertEqual(self.report["tests"]["tie"]["exact_difference"],1)
        self.assertEqual(self.report["compile"]["source"],
                         sha256((HERE/"dispatch_pick.hia").read_bytes()).hexdigest())

    def test_errors(self):
        rng = random.Random(95242)
        for k in range(180):
            rows = []
            for _ in range(k%25):
                base = rng.randrange(1000000,100000000)
                rows.append([base]+[base+rng.randrange(-3,4) for j in range(18)])
            values = d.column(rows)
            best = values.index(min(values))
            if d.certified(rows,best):
                self.assertEqual(best,d.exact(rows))
            if k%25==0:
                self.assertEqual(best,0)
                self.assertFalse(d.certified(rows,1))
            answer,_ = d.live(rows,[],Oracle(),[],Counter())
            self.assertEqual(answer,w.GRID[d.exact(rows)])

    def test_sequence(self):
        c = Counter()
        costs = d.training(self.plan,Oracle(),[],c)
        for i,j in enumerate(self.plan["graph"]["peers"]):
            q,_ = d.live(costs[i]+costs[j],[(1,2)]*144,Oracle(),[],c)
            self.assertEqual(q,self.report["deployed"][i]["choice"])
        self.assertEqual(dict(c),self.report["counters"])
        self.assertEqual(sum(r["n"] for r in self.report["deployed"]),576)
        self.assertEqual(sum(r["dual"] for r in self.report["deployed"]),477)
        self.assertTrue(all(row["H"][0]>row["N"][0] for row in self.report["control"]))

    @unittest.skipUnless(all(os.getenv(k) for k in ("HIA","CC_HIA","SHOW80")),"pinned HIA")
    def test_program(self):
        got = d.run(Path(os.environ["HIA"]),Path(os.environ["CC_HIA"]),
                    Path(os.environ["SHOW80"])/"pub80a")
        self.assertEqual(got,{k:v for k,v in self.report.items() if k not in ("compilation","solve","control")})


if __name__=="__main__":
    unittest.main()
