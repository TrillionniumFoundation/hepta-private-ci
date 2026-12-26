from hashlib import sha256
import json
from pathlib import Path
from unittest import TestCase

ROOT = Path(__file__).parent


def read(name):
    return json.loads((ROOT/name).read_bytes())


class Evidence(TestCase):
    def test_bindings(self):
        l,r = read("sealed.json"),read("results.json")
        self.assertEqual(sha256((ROOT/"sealed.json").read_bytes()).hexdigest(),r["lock"])
        for k,v in l["source"].items():
            self.assertEqual(sha256((ROOT/k).read_bytes()).hexdigest(),v)
        self.assertEqual(len(l["banks"]),14)
        for b in l["banks"]:
            self.assertEqual(b["tables"]["sparse"]["valid"],32)
            self.assertLess(b["tables"]["sparse"]["size"],524288)
        self.assertEqual((r["checked"],r["adoptions"]),(6720,0))
        self.assertTrue(r["summary"]["qualified"])
        self.assertFalse(r["summary"]["merged"])
        self.assertEqual(r["summary"]["eligible"],["adam16","adam32"])
        self.assertTrue(all(not q["multiple"] for q in r["routing"].values()))
        self.assertEqual(r["routing"]["near"]["external"],19)
        self.assertEqual(r["same_text"]["near"],2)
        for m in ("sparse","merged","adam16","adam32"):
            s = r["rows"][m]
            self.assertEqual((s["registered"]["hits"],s["rewrite"]["hits"]),(448,855))
            self.assertGreaterEqual(r["minimum"][m],1)
            self.assertEqual(s["near"]["kept"],4461 if m=="merged" else 4480)
            self.assertEqual(s["near"]["sum_kl"]/4480>.005,m=="merged")
        self.assertLess(r["minimum"]["raise"],1)
        self.assertEqual(r["rows"]["member"]["rewrite"]["hits"],893)
        self.assertEqual(r["rows"]["member"]["near"]["active"],0)

    def test_two_measurements(self):
        for name in ("time.json","time_repeat.json"):
            t = read(name)
            for unit in ("cpu_ms","wall_ms"):
                row = t["account"][unit]
                for k,v in row["methods"].items():
                    self.assertAlmostEqual(row["common"]+v["fit"]+v["apply"],v["total"])
                for k in ("adam16","adam32"):
                    self.assertLess(row["methods"]["sparse"]["total"],row["methods"][k]["total"])
                self.assertLess(row["methods"]["raise"]["total"],row["methods"]["sparse"]["total"])
