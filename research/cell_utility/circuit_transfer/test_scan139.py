import json
import os
from pathlib import Path
import unittest
import review139 as r
import scan_steps as s

SCANS = json.loads((s.HERE/"scan139.json").read_bytes())
RESULT = json.loads((s.HERE/"review139.json").read_bytes())
INPUT = os.getenv("AUDIT_STEPS")


class Updated(unittest.TestCase):
    def test_heads(self):
        old = json.loads((s.HERE/"scan133.json").read_bytes())
        self.assertEqual([v["end"] for v in old],[v["start"] for v in SCANS])
        self.assertEqual([v["main"] for v in old],[v["main"] for v in SCANS])
        self.assertEqual([sum(v[k] for v in SCANS) for k in ("heads","moved","commits","paths","docs","bytes")],
                         [6344,8,62,230,53,320029])

    def test_summary(self):
        self.assertEqual(RESULT["edits"]["primary"]["timing_worlds"],41)
        self.assertEqual(RESULT["edits"]["further"][0][2],3)
        self.assertEqual(RESULT["acceptance"]["adoption"],[5,4,2])
        self.assertEqual(RESULT["acceptance"]["same"],[5,6])
        self.assertEqual(RESULT["payload"]["wait"],[22,19,-156])
        self.assertEqual(RESULT["routing"]["context"][2][4],134)
        self.assertEqual([RESULT["actions"][k][2] for k in ("41","83","127")],[177,173,166])

    @unittest.skipUnless(INPUT,"source archives")
    def test_source(self):
        base = Path(INPUT)
        self.assertEqual(s.run(base,"88","94","99","105","110","115","124","130","133","139"),SCANS)
        m = s.material(base,"139")
        self.assertEqual(len(m),17)
        self.assertEqual(r.recalc(m),RESULT)
        m["fp_robust/release.json"]["items"]["direct"]["readback"]["restored"] = False
        with self.assertRaises(ValueError):
            r.edits(m)
        m["v10b_utility_controls/observations.json"]["cases"][0]["gain"][0] += 1
        with self.assertRaises(ValueError):
            r.acceptance(m)
        m["cell_routing_20261226/paired_receipts.json"]["pairs"]["delta"][4] += 1
        with self.assertRaises(ValueError):
            r.routing(m)


if __name__=="__main__":
    unittest.main()
