import json
import os
from pathlib import Path
import unittest

import scan_steps as s
import review115 as r

REPORT = json.loads((s.HERE/"review115.json").read_bytes())
SCANS = json.loads((s.HERE/"scan115.json").read_bytes())
INPUT = os.getenv("AUDIT_STEPS")


class Revision(unittest.TestCase):
    def test_sizes(self):
        old = json.loads((s.HERE/"scan110.json").read_bytes())
        self.assertEqual([x["end"] for x in old],[x["start"] for x in SCANS])
        self.assertEqual([x["main"] for x in old],[x["main"] for x in SCANS])
        self.assertEqual([sum(x[k] for x in SCANS) for k in ("heads","moved","commits","paths","docs","bytes")],
                         [6344,11,162,1130,98,566800])

    def test_numbers(self):
        self.assertFalse(REPORT["qualified"])
        self.assertEqual(REPORT["edits"]["rank"][0]["five"],[48,48,62,31])
        self.assertEqual(REPORT["edits"]["rank"][1]["five"],[48,48,0,0])
        self.assertEqual(REPORT["restore"]["gradient2"],[11,12,45])
        self.assertEqual(REPORT["lease"]["periodic"]["6"],[12,4,6])
        self.assertEqual(REPORT["routing"]["decreases"],12)
        self.assertEqual(REPORT["routing"]["frozen"]["script"]["shared"],[76,944,4,82880])

    @unittest.skipUnless(INPUT,"pinned reports")
    def test_public(self):
        root = Path(INPUT)
        self.assertEqual(s.run(root,"88","94","99","105","110","115"),SCANS)
        files = s.material(root,"115")
        self.assertEqual(len(files),22)
        self.assertEqual(r.recalc(files),REPORT)
        files["wait4-mix.json"]["cases"][5]["span_ns"] += 1
        with self.assertRaises(ValueError):
            r.lease(files)
        files["residual_rank.json"]["groups"][0]["requests"][0]["scores"]["five"]["protected_set"] = False
        with self.assertRaises(ValueError):
            r.edits(files)
        files["circuit_sdk.json"]["runs"]["script"]["primary"][1] += 1
        with self.assertRaises(ValueError):
            r.routing(files)


if __name__=="__main__":
    unittest.main()
