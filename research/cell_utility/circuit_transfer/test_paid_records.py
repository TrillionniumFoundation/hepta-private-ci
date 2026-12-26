from hashlib import sha256
import json
import unittest

import observed_check as native
from paid_study import PLAN,HERE,FIELDS,gate


class TestPaidRecords(unittest.TestCase):
    def test_paid(self):
        root=json.loads((HERE/"paid_result.json").read_bytes())
        self.assertEqual(root["plan"],PLAN)
        self.assertEqual(len(root["files"]),18)
        for k,pin in {**root["code"],**root["files"]}.items():
            self.assertEqual(sha256((HERE/k).read_bytes()).hexdigest(),pin)
        count=cost=0
        for order in ("forward","reverse"):
            def get(key):
                nonlocal count,cost
                record=json.loads((HERE/("paid_"+order+"_"+key+".json")).read_bytes())
                for v in record.values():
                    d=v["total"]
                    self.assertEqual(len(v["parts"]),4)
                    self.assertEqual(d,{k:sum(p[k] for p in v["parts"]) for k in FIELDS})
                    self.assertEqual(d["n"],5280)
                    self.assertEqual(d["calls"],d["n"]+d["mandatory"]+d["chosen"]+d["probes"])
                    self.assertEqual(d["ok"],d["n"]-d["improvable"]+d["served_hits"])
                    self.assertEqual(d["fifths"],5*d["ok"]-d["calls"])
                    count+=d["n"]
                    cost+=d["calls"]
                return record
            fixed=get("fixed")
            self.assertEqual(fixed["cold"],fixed["stop"])
            for seed in range(8):
                sampled=get(str(seed))
                a=sampled["serve"]
                b=sampled["hide"]
                self.assertEqual([p["path"] for p in a["parts"]],[p["path"] for p in b["parts"]])
                self.assertEqual(a["total"]["ok"]-b["total"]["ok"],a["total"]["probe_hits"])
                g=gate({**fixed,**sampled})
                self.assertEqual(g,root["gates"][order+"_"+str(seed)])
                self.assertFalse(g["passed"])
                if order=="forward" and not seed:
                    self.assertEqual((a["total"]["ok"],a["total"]["calls"]),(4916,9593))
                    self.assertEqual(g["parts"],[-266,-206,-272,-330])
        self.assertEqual(root["evaluation"],dict(n=count,calls=cost,reference=2*count))
        self.assertEqual(cost+root["calibration"]["source"]["calls"],root["simulator_calls"])

    def test_native(self):
        path=HERE/"observed_result.json"
        native.verify(path,HERE)
        w=json.loads(path.read_bytes())
        self.assertEqual(sha256(native.source(26)).hexdigest(),w["native"]["source"])
        self.assertEqual(sha256((HERE/"observed_check.py").read_bytes()).hexdigest(),w["code"])
        p=w["totals"]
        self.assertEqual(p["decisions"],p["missing"]+p["updates"])
        self.assertEqual(p["requests"],4*p["decisions"]+p["streams"])
        self.assertEqual(p["updates"],p["probes"]+p["chosen"])
        self.assertEqual(p["fifths"],5*p["ok"]-p["calls"])
        self.assertEqual(p["calls"],153493)
