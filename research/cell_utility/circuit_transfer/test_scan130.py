import json
import os
from pathlib import Path
import unittest
import review130 as r
import scan_steps as s

SCANS = json.loads((s.HERE/"scan130.json").read_bytes())
RESULT = json.loads((s.HERE/"review130.json").read_bytes())
INPUT = os.getenv("AUDIT_STEPS")


class Updated(unittest.TestCase):
    def test_heads(self):
        old = json.loads((s.HERE/"scan124.json").read_bytes())
        self.assertEqual([v["end"] for v in old],[v["start"] for v in SCANS])
        self.assertEqual([v["main"] for v in old],[v["main"] for v in SCANS])
        self.assertEqual([sum(v[k] for v in SCANS) for k in ("heads","moved","commits","paths","docs","bytes")],
                         [6344,12,107,616,70,490208])

    def test_summary(self):
        self.assertFalse(RESULT["qualified"])
        h = list(RESULT["host"].values())
        self.assertEqual([sum(col) for col in zip(*h,strict=True)],
                         [1920,2795,182,640,2,534,13,17,17,48])
        self.assertEqual(RESULT["students"]["paths"]["once"],[4768,112,0,10552,2398,1,5,0])
        self.assertEqual(RESULT["value"][1][1],[7,26,-2471])
        self.assertEqual([x[1] for x in RESULT["delivery"]["misses"]],[192,183])
        for item in RESULT["action"].values():
            self.assertLess(item["joint8"][0],item["plain8"][0])
            self.assertGreater(item["joint8"][3],item["plain8"][3])

    @unittest.skipUnless(INPUT,"inventories and source material")
    def test_source(self):
        path = Path(INPUT)
        self.assertEqual(s.run(path,"88","94","99","105","110","115","124","130"),SCANS)
        m = s.material(path,"130")
        self.assertEqual(len(m),16)
        self.assertEqual(r.recalc(m),RESULT)
        m["action_transfer/test.json"]["groups"]["all"]["models"]["joint8_41"]["free"]["hits"] += 1
        with self.assertRaises(ValueError):
            r.action(m)
        m["direct_compose_splice/results.json"]["domains"]["retail"]["held"]["keys"] = ""
        with self.assertRaises(ValueError):
            r.host(m)
        m["v10b_pacer_delivery/fixed.json"]["production"] = True
        with self.assertRaises(ValueError):
            r.delivery(m)


if __name__=="__main__":
    unittest.main()
