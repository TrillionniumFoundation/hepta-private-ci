import json
import os
from pathlib import Path
import unittest

import scan_steps as s
import review94 as r

REPORT = json.loads((s.HERE/"review94.json").read_bytes())
SCANS = json.loads((s.HERE/"scan94.json").read_bytes())
INPUT = os.getenv("AUDIT_STEPS")


class Revision(unittest.TestCase):
    def test_sizes(self):
        base = json.loads((s.HERE/"scan88.json").read_bytes())
        self.assertEqual([v["end"] for v in base],[v["start"] for v in SCANS])
        self.assertEqual([v["main"] for v in base],[v["main"] for v in SCANS])
        self.assertEqual([sum(v[k] for v in SCANS) for k in ("heads","moved","commits","docs","bytes")],
                         [6344,12,162,102,640209])

    def test_decisions(self):
        self.assertFalse(REPORT["production"])
        self.assertEqual(REPORT["payment"]["checked"],76)
        self.assertEqual(REPORT["column"]["wins"],[16,15,15])
        self.assertEqual([v["complete"][2]-v["complete"][1] for v in REPORT["ticket"].values()],
                         [-2,-2,-3])
        self.assertEqual([REPORT["delay"][n][-1] for n in ("middle_cap","middle_free")],[150,143])

    @unittest.skipUnless(INPUT,"published files")
    def test_public(self):
        root = Path(INPUT)
        self.assertEqual(s.run(root,"88","94"),SCANS)
        files = s.material(root,"94")
        self.assertEqual(r.recalc(files),REPORT)
        files["online_value.json"]["panels"]["long"]["classes"]["1_1"]["exit"][0] = "108"
        with self.assertRaises(ValueError):
            r.recalc(files)


if __name__=="__main__":
    unittest.main()
