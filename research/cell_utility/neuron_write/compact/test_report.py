from hashlib import sha256
import json
from pathlib import Path
from unittest import TestCase

HERE = Path(__file__).parent


def saved(k):
    return json.loads((HERE/(k+".json")).read_bytes())


class Audit(TestCase):
    def test_selection(self):
        r = saved("results")
        lock = saved("sealed")
        self.assertEqual(sha256((HERE/"sealed.json").read_bytes()).hexdigest(),r["lock"])
        self.assertEqual((HERE/"seed.txt").read_text().strip(),lock["seed"])
        self.assertEqual((lock["pool"]["chosen"],lock["pool"]["overlap"],lock["examples"]),(512,0,0))
        self.assertEqual(len(lock["banks"]),16)
        for k,v in lock["source"].items():
            self.assertEqual(sha256((HERE/k).read_bytes()).hexdigest(),v)
        self.assertEqual(sum(g["tables"]["sparse"]["valid"] for g in lock["banks"]),512)
        self.assertTrue(all(g["tables"]["sparse"]["size"]==427296 for g in lock["banks"]))
        for k,row in r["rows"]["sparse"].items():
            for field,value in row.items():
                self.assertAlmostEqual(value,sum(g["rows"][k][field] for g in r["banks"]),places=9)
        self.assertEqual(r["checked"],sum(x["count"] for x in r["rows"]["sparse"].values()))

    def test_conflict(self):
        c = saved("conflict")
        r = saved("results")
        self.assertEqual(c["examples"],r["examples"])
        self.assertEqual(c["aggregate"]["active"],r["rows"]["sparse"]["near"]["active"])
        for k,v in c["aggregate"].items():
            self.assertAlmostEqual(sum(x.get(k,0) for x in c["banks"]),v)
        self.assertLessEqual(c["aggregate"]["free_kl"],r["rows"]["sparse"]["near"]["sum_kl"])

    def test_joint(self):
        r = saved("results")
        flags = r["summary"]["primary"]
        for k,v in r["rows"]["sparse"].items():
            pos = k in ("registered","rewrite")
            target = (.75 if k=="rewrite" else .95)*v["count"]
            measure = "hits" if pos else "kept"
            self.assertEqual(flags[k],v[measure]>=max(target,r["rows"]["adam32"][k][measure])
                and not v["failed"] and not v["short"] and v.get("sum_kl",0.)<=.005*v["count"])
        self.assertEqual(all(flags.values()) and r["summary"]["small"],r["summary"]["complete"])
        for name in ("time","time_repeat"):
            t = saved(name)
            for unit,x in t["account"].items():
                for k,v in x["methods"].items():
                    self.assertEqual(v["intervention"],t["steps"][unit][k])
                    self.assertAlmostEqual(v["total"],x["common"]+v["fit"]+v["intervention"])
                self.assertEqual(x["faster"]["adam32"],x["methods"]["sparse"]["total"]<x["methods"]["adam32"]["total"])
