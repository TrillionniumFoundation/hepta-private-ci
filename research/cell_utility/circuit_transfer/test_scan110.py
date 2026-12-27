import json
import os
from pathlib import Path
import unittest

import scan_steps as s
import review110 as r

REPORT = json.loads((s.HERE/"review110.json").read_bytes())
SCANS = json.loads((s.HERE/"scan110.json").read_bytes())
INPUT = os.getenv("AUDIT_STEPS")


class Revision(unittest.TestCase):
    def test_sizes(self):
        old = json.loads((s.HERE/"scan105.json").read_bytes())
        self.assertEqual([x["end"] for x in old],[x["start"] for x in SCANS])
        self.assertEqual([x["main"] for x in old],[x["main"] for x in SCANS])
        self.assertEqual([sum(x[k] for x in SCANS) for k in ("heads","moved","commits","paths","docs","bytes")],
                         [6344,12,164,1357,129,2708498])

    def test_numbers(self):
        self.assertFalse(REPORT["qualified"])
        self.assertEqual(REPORT["transfer"]["first"],[10,62,4604,51584])
        self.assertEqual(REPORT["native"]["hsc"],[24,12,71350,1665888])
        self.assertEqual(REPORT["routes"]["retail"][-3:],[862,11200,8674])
        self.assertEqual([v[-1] for v in REPORT["ticket"]],[False,True,False])
        self.assertEqual(REPORT["service"]["late"]["25"],[352]*3)
        for k,v in REPORT["transfer"]["replica"].items():
            self.assertEqual(v["envelope"][0],v["zero_base_gain"]+v["remaining_gain"])

    @unittest.skipUnless(INPUT,"reports")
    def test_public(self):
        root = Path(INPUT)
        self.assertEqual(s.run(root,"88","94","99","105","110"),SCANS)
        files = s.material(root,"110")
        self.assertEqual(len(files),22)
        self.assertEqual(r.recalc(files),REPORT)
        files["replica_counts.json"]["tasks"]["ifeval"]["paired"]["p50c"][0][-1] += 1
        with self.assertRaises(ValueError):
            r.wsp(files)
        files["ticket/hsc.json"]["cases"]["10_0"]["rows"] += 1
        with self.assertRaises(ValueError):
            r.native(files)
