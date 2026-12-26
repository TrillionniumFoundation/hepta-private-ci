import json
from pathlib import Path
import unittest

from .changes1115 import transition

HERE = Path(__file__).parent


class Study(unittest.TestCase):
    def test_snapshots(self):
        def read(f):
            return json.loads((HERE/(f+".json")).read_bytes())
        c = read("changes1115")
        h = read("hepta_trees_1115")
        v = read("variants_1115")
        self.assertEqual(h["snapshot"], v["snapshot"])
        self.assertEqual((h["snapshot"]["count"], h["roots"], h["trees"]), (5907,5867,96435))
        self.assertEqual(v["overall"]["blobs"], 30065)
        for name, count in (("hepta", 10), ("chain", 4)):
            refs = read("changes1115_refs")[name]
            self.assertEqual(len(refs), count)
            self.assertEqual(set(c[name]), set(refs))
            for key in c[name+"_total"]:
                self.assertEqual(c[name+"_total"][key], sum(z.get(key,0) for z in c[name].values()))
        self.assertEqual(c["checks"]["file_pins"], 32)
        self.assertFalse(c["checks"]["mode"] or c["checks"]["context"])

    def test_training_digest(self):
        expected = {'airline': '5e29e908be86916dab0d2ab25b0f05d3588e9712056b302d07b70e27f778d049', 'retail': '37eb5fafff426850a9c53f07f1c195b7fc98eec1209dc67e3786b0e4f3b57232'}
        c = json.loads((HERE/"changes1115.json").read_bytes())
        for dom in ("airline","retail"):
            row = c[dom]
            self.assertEqual(row["sequence"]["full_bp"]["trials"], row["sequence"]["direct"]["trials"])
            self.assertEqual(len(row["hia"]), 2)
            self.assertTrue(all(t["hia"] > max(t["cpp"], t["dense"]) for t in row["hia"]))
            self.assertEqual(row["direct"]["weights"], expected[dom])

    def test_leave_one(self):
        rows = [[1,0,[[0,0,0],[1,0,0]]], [0,4,[[0,3,1],[0,2,1]]]]
        stats = dict(gain_pp=37.5, wins=1, losses=1, min_task_pp=-25, min_delete_one_pp=-25)
        self.assertEqual(transition(rows, stats), (37.5, 75))
        with self.assertRaises(ValueError):
            transition(rows, dict(stats, wins=2))
