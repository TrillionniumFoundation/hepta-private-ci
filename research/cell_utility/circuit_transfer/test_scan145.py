import json
import os
from pathlib import Path
import unittest
import review145 as r
import scan_steps as s

SCANS = json.loads((s.HERE/"scan145.json").read_bytes())
RESULT = json.loads((s.HERE/"review145.json").read_bytes())
INPUT = os.getenv("AUDIT_STEPS")


class Updated(unittest.TestCase):
    def test_heads(self):
        old = json.loads((s.HERE/"scan139.json").read_bytes())
        self.assertEqual([v["end"] for v in old],[v["start"] for v in SCANS])
        self.assertEqual([v["main"] for v in old],[v["main"] for v in SCANS])
        self.assertEqual([sum(v[k] for v in SCANS) for k in ("heads","moved","commits","paths","docs","bytes")],
                         [6344,11,96,597,77,470507])

    def test_summary(self):
        self.assertEqual(RESULT["edit"]["base"][4],22)
        self.assertEqual(RESULT["edit"]["lower"][4],21)
        self.assertEqual(RESULT["head"]["scores"]["main"],[188,1317,342,4946])
        self.assertEqual(RESULT["stream"]["later"]["ahead_ms"],0)
        self.assertEqual(RESULT["teachers"]["verified"]["first"]["bp"][1],[512,20,839])
        self.assertEqual(RESULT["relay"]["retail"][1],[5906400,171094,150945])
        self.assertEqual(RESULT["chain"]["six"]["model/consumer"],[6,5,1,0])
        self.assertEqual(RESULT["live"]["copy"][1],2)

    @unittest.skipUnless(INPUT,"source archives")
    def test_source(self):
        base = Path(INPUT)
        self.assertEqual(s.run(base,"88","94","99","105","110","115","124","130","133","139","145"),SCANS)
        m = s.material(base,"145")
        self.assertEqual(len(m),18)
        self.assertEqual(r.recalc(m),RESULT)
        m["qwen_full/smoke.json"]["cases"][-1]["hash"] = ""
        with self.assertRaises(ValueError):
            r.edit(m)
        m["v10b_expert_coverage/coverage.json"]["trials"][0]["panels"]["consumer"]["anchor"]["files"][0][4] += 1
        with self.assertRaises(ValueError):
            r.chain(m)
        m["v10b_reader_overlap/summary.json"]["trials"][0]["combined"] = False
        with self.assertRaises(ValueError):
            r.live(m)
        m["timing/results.json"]["panel"]["same"]["PE"]["follow"]["correct"] -= 1
        with self.assertRaises(ValueError):
            r.stream(m)


if __name__=="__main__":
    unittest.main()
