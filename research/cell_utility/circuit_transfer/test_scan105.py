from copy import deepcopy
import json
import os
from pathlib import Path
import unittest

import scan_steps as s
import scan_tree as t
import review105 as r

REPORT = json.loads((s.HERE/"review105.json").read_bytes())
SCANS = json.loads((s.HERE/"scan105.json").read_bytes())
INPUT = os.getenv("AUDIT_STEPS")


class Revision(unittest.TestCase):
    def test_sizes(self):
        base = json.loads((s.HERE/"scan99.json").read_bytes())
        self.assertEqual([v["end"] for v in base],[v["start"] for v in SCANS])
        self.assertEqual([v["main"] for v in base],[v["main"] for v in SCANS])
        self.assertEqual([sum(v[k] for v in SCANS) for k in ("heads","moved","commits","paths","docs","bytes")],
                         [6344,12,211,1814,163,2969259])

    def test_decisions(self):
        self.assertFalse(REPORT["production"])
        self.assertEqual(REPORT["native"],[4685,49,993,7,4,6])
        self.assertEqual([row[2] for row in REPORT["ticket"]],[233,215,270])
        self.assertEqual([row[6][1]-row[7][1] for row in REPORT["ticket"]],[-44,0,-14])
        self.assertEqual([sum(r[j] for r in REPORT["joining"] if r[2]==6) for j in (3,4)],[8,0])
        self.assertEqual([sum(v[i] for v in REPORT["sdk"]["counts"].values()) for i in range(3)],[44]*3)

    @unittest.skipUnless(INPUT,"published files")
    def test_public(self):
        root = Path(INPUT)
        self.assertEqual(s.run(root,"88","94","99","105"),SCANS)
        f = s.material(root,"105")
        self.assertEqual(r.recalc(f),REPORT)
        altered = deepcopy(f)
        altered["sdk_student.json"]["results"]["both"]["tally"]["compose"]["unique"][0][0] += 1
        with self.assertRaises(ValueError):
            r.recalc(altered)
        f["summary.json"]["runs"][0]["windows"][0]["fixture"]["successor_late_ns"] += 1
        with self.assertRaises(ValueError):
            r.recalc(f)

    @unittest.skipUnless(INPUT,"tree diff")
    def test_tree(self):
        root = Path(INPUT)/"recheck105"
        changes = json.loads((s.HERE/"snap105.json").read_bytes())[1]["changes"]
        big = [row for row in changes if row["paths"]>=300]
        self.assertEqual(sorted(c["paths"] for c in big),[351,451])
        for c in big:
            files = json.loads((root/("pool"+c["to"]+".json")).read_bytes())
            files[c["tree_pair"][0]][0][0] += "_changed"
            with self.assertRaises(ValueError):
                t.walk(c["tree_pair"],files.__getitem__)


if __name__=="__main__":
    unittest.main()
