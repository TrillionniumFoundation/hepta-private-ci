import json
import os
from pathlib import Path
import unittest

import scan_steps as s
import review99 as r

REPORT = json.loads((s.HERE/"review99.json").read_bytes())
SCANS = json.loads((s.HERE/"scan99.json").read_bytes())
INPUT = os.getenv("AUDIT_STEPS")


class Revision(unittest.TestCase):
    def test_sizes(self):
        base = json.loads((s.HERE/"scan94.json").read_bytes())
        self.assertEqual([v["end"] for v in base],[v["start"] for v in SCANS])
        self.assertEqual([v["main"] for v in base],[v["main"] for v in SCANS])
        self.assertEqual([sum(v[k] for v in SCANS) for k in ("heads","moved","commits","docs","bytes")],
                         [6344,11,188,109,708471])

    def test_decisions(self):
        self.assertFalse(REPORT["production"])
        self.assertEqual(REPORT["ticket"]["fits"], 240)
        self.assertEqual([REPORT["ticket"]["seeds"][s]["short"] for s in ("41", "83", "127")],
                         [-195, -47, -184])
        self.assertEqual(REPORT["peer"]["delta"], [38, -38, 4064, 0])
        self.assertEqual(REPORT["credit"]["complete"], [-5, -10, 2])
        self.assertEqual(sum(row[0] for row in REPORT["release"]), 30)
        self.assertEqual(REPORT["pager"]["wider"][1], [0, 51200])

    @unittest.skipUnless(INPUT,"published files")
    def test_public(self):
        root = Path(INPUT)
        self.assertEqual(s.run(root,"88","94","99"),SCANS)
        files = s.material(root,"99")
        self.assertEqual(r.recalc(files),REPORT)
        files["results.json"]["results"]["aligned"]["hits"][1] += 1
        with self.assertRaises(ValueError):
            r.recalc(files)


if __name__=="__main__":
    unittest.main()
