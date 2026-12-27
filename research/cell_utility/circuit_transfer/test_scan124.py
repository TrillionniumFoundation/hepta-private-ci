import json
import os
from pathlib import Path
import unittest
import review124 as r
import scan_steps as s

SCANS = json.loads((s.HERE/"scan124.json").read_bytes())
RESULT = json.loads((s.HERE/"review124.json").read_bytes())
INPUT = os.getenv("AUDIT_STEPS")


class Updated(unittest.TestCase):
    def test_heads(self):
        old = json.loads((s.HERE/"scan115.json").read_bytes())
        self.assertEqual([v["end"] for v in old],[v["start"] for v in SCANS])
        self.assertEqual([v["main"] for v in old],[v["main"] for v in SCANS])
        self.assertEqual([sum(v[k] for v in SCANS) for k in ("heads","moved","commits","paths","docs","bytes")],
                         [6344,11,235,3161,536,3171112])

    def test_summary(self):
        self.assertFalse(RESULT["qualified"])
        self.assertEqual(RESULT["joint"]["harm"],[72,42])
        self.assertEqual(RESULT["timing"]["skill1"][-2:],[4.143,3.736])
        self.assertEqual(RESULT["joint"]["small"],[24,204,1956])
        self.assertEqual(RESULT["graft"]["0_L2"]["formats"]["bf16"],[1000,3400,1000,10000])

    @unittest.skipUnless(INPUT,"full inventories and original summaries")
    def test_raw(self):
        base = Path(INPUT)
        self.assertEqual(s.run(base,"88","94","99","105","110","115","124"),SCANS)
        material = s.material(base,"124")
        self.assertEqual(len(material),33)
        self.assertEqual(r.recalc(material),RESULT)
        material["center0_L1.json"]["metrics"]["bf16"]["centered"]["qa"] -= 1
        with self.assertRaises(ValueError):
            r.graft(material)
        material["ridge_worlds.json"]["rows"][17][-1][7] += 1
        with self.assertRaises(ValueError):
            r.joint(material)
        material["owner_leave.json"]["rows"]["skill1"]["early"]["records"] += 1
        with self.assertRaises(ValueError):
            r.timing(material)


if __name__=="__main__":
    unittest.main()
