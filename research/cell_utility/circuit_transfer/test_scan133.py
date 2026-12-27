import json
import os
from pathlib import Path
import unittest
import review133 as r
import scan_steps as s

SCANS = json.loads((s.HERE/"scan133.json").read_bytes())
RESULT = json.loads((s.HERE/"review133.json").read_bytes())
INPUT = os.getenv("AUDIT_STEPS")


class Updated(unittest.TestCase):
    def test_heads(self):
        old = json.loads((s.HERE/"scan130.json").read_bytes())
        self.assertEqual([v["end"] for v in old],[v["start"] for v in SCANS])
        self.assertEqual([v["main"] for v in old],[v["main"] for v in SCANS])
        self.assertEqual([sum(v[k] for v in SCANS) for k in ("heads","moved","commits","paths","docs","bytes")],
                         [6344,8,61,447,43,250433])

    def test_summary(self):
        self.assertFalse(RESULT["accepted"])
        self.assertEqual(RESULT["transfer"]["retail"],[104,107,111,112])
        self.assertEqual(RESULT["release"]["late"],[1101007542])
        for v in RESULT["fits"].values():
            self.assertEqual(v["load"],[31553792,10717760])
            self.assertLess(v["ms"]["block"],v["ms"]["plain"])
            self.assertLess(v["correct"][2],181)

    @unittest.skipUnless(INPUT,"source files and inventories")
    def test_recheck(self):
        base = Path(INPUT)
        self.assertEqual(s.run(base,"88","94","99","105","110","115","124","130","133"),SCANS)
        m = s.material(base,"133")
        self.assertEqual(len(m),10)
        self.assertEqual(r.recalc(m),RESULT)
        m["action_transfer/factored.json"]["41"]["block"]["test_changed"][0] = True
        with self.assertRaises(ValueError):
            r.timing(m)
        m["direct_compose_rank/results.json"]["domains"]["airline"]["verified"]["success"]["prior"] += 1
        with self.assertRaises(ValueError):
            r.compare(m)


if __name__=="__main__":
    unittest.main()
