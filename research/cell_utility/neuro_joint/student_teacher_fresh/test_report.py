from hashlib import sha256
import json
from unittest import TestCase

from . import freeze as f


class Verification(TestCase):
    def test_locks(self):
        raw = (f.HERE/"lock.json").read_bytes()
        out = json.loads((f.HERE/"results.json").read_bytes())
        self.assertEqual(out["lock"],sha256(raw).hexdigest())
        self.assertEqual(out["seed"],sha256((f.HERE/"seed.txt").read_bytes()).hexdigest())
        frozen = json.loads(raw)
        self.assertEqual(f.stamp()["files"],frozen["files"])
        inventory = out["inventory"]
        self.assertEqual(inventory["accounts"],512)
        self.assertEqual(inventory["examples"],2560)
        self.assertEqual(inventory["orders"],2048)
        self.assertEqual(inventory["files"],dict(files=33,published=18,extra=15))
        self.assertFalse(inventory["dev"])
        self.assertTrue(out["unchanged"])
        for key in ("database","tasks"):
            self.assertNotEqual(inventory[key],frozen["development"]["inventory"][key])

    def test_metrics(self):
        out = json.loads((f.HERE/"results.json").read_bytes())
        total = 0
        for cap,table in out["results"].items():
            self.assertEqual(set(table),set(f.r.ARMS))
            self.assertEqual(table["fixed"],table["mention_first"])
            self.assertEqual(table["first_compatible"]["groups"]["blind"]["net"],out["limits"][cap]["sample_seek"])
            for arm,row in table.items():
                self.assertEqual(set(row["groups"]),set(f.d.KINDS))
                self.assertEqual(row["raw"]["trials"],2560)
                total += row["raw"]["reads"]
                for k,v in row["raw"].items():
                    self.assertEqual(v,sum(r["raw"][k] for r in row["groups"].values()))
                self.assertAlmostEqual(row["net"],row["correct"]-row["reads"]/50)
                self.assertLessEqual(row["reads"],int(cap))
                self.assertLessEqual(row["groups"]["blind"]["correct"],.5)
                self.assertLessEqual(row["groups"]["blind"]["net"],out["limits"][cap]["sample_upper"])
        self.assertEqual(total,out["tool_calls"])
        self.assertEqual(set(f.r.PRIMARY),set(out["paired"]))
        self.assertEqual(out["all_pass"],all(k["ci"][0]>0 for k in out["paired"].values()))
        table = out["results"]["3"]
        for arm,comp in out["paired"].items():
            self.assertAlmostEqual(comp["diff"],table[f.r.MAIN]["net"]-table[arm]["net"])
            self.assertAlmostEqual(comp["diff"],sum(out["by_kind"][arm].values())/5)
