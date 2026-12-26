from fractions import Fraction as Q
import json
import os
from pathlib import Path
import unittest

import review88 as r
import scan88 as s

SCANS = json.loads((s.HERE/"scan88.json").read_bytes())
REVIEW = json.loads((s.HERE/"review88.json").read_bytes())
ROOT = os.getenv("SCAN88")
OLD = os.getenv("SCAN82")


class Reference(unittest.TestCase):
    def test_bounds(self):
        self.assertEqual([(v["heads"],v["unique"],v["moved"],v["added"]) for v in SCANS],
                         [(5910,5906,7,3),(434,432,2,0)])
        self.assertEqual(sum(v["docs"] for v in SCANS),102)
        self.assertEqual(sum(v["bytes"] for v in SCANS),653239)
        self.assertEqual([a["end"] for a in SCANS],[a["end"] for a in REVIEW["branches"]])
        self.assertEqual([a["changed"] for a in REVIEW["branches"]],[6,2])
        self.assertEqual(REVIEW["reported"]["new"],0)
        self.assertFalse(REVIEW["production"])

    def test_numerators(self):
        self.assertEqual([v[3]-v[2] for v in REVIEW["ticket"]],[9,1,-4])
        self.assertEqual(REVIEW["counts"]["retail/test"],[7,8])
        self.assertEqual(REVIEW["counts"]["airline/test"],[14,14])
        self.assertEqual(len(REVIEW["priced"]),8)
        strong = REVIEW["priced"]["positive"]
        self.assertLess(Q(strong[2][0]),Q(strong[0][0]))
        self.assertGreater(Q(strong[1][0]),Q(strong[0][0]))
        self.assertEqual([row[1] for row in REVIEW["priced"]["shift"]],[3,4,5])
        self.assertEqual([row[1] for row in REVIEW["priced"]["untrusted"]],[640]*3)

    def test_bad_mapping(self):
        with self.assertRaises(ValueError):
            r.by_name(b"a\trefs/heads/q\nb\trefs/heads/q\n")
        with self.assertRaises(ValueError):
            s.scan({"main":"a"},{"sweep":{"del":[],"main":"b"}},Path("."))

    @unittest.skipUnless(OLD and ROOT,"pinned public summaries")
    def test_all(self):
        a,b = Path(OLD),Path(ROOT)
        self.assertEqual(s.run(a,b),SCANS)
        self.assertEqual(r.run(a,b),REVIEW)
        p = b/"delta"/json.loads((s.HERE/"source88.json").read_bytes())[1]["commit"]
        folder = p/"qualification"/"trajectory-useful-learning"
        parts,total = [json.loads((folder/("priced_"+f+".json")).read_bytes())
                       for f in ("shards","totals")]
        parts[0]["data"]["positive"]["middle"]["proxy"] += 1
        with self.assertRaises(ValueError):
            r.prices(parts,total)

    @unittest.skipUnless(ROOT and all((Path(ROOT)/f"list{i}").exists() for i in (0,1)),
                         "independent pages at collection time")
    def test_pages(self):
        for i,row in enumerate(SCANS):
            heads = r.by_name((Path(ROOT)/f"list{i}").read_bytes())
            self.assertEqual(s.fold(heads),row["end"])
            self.assertEqual(len(heads),row["heads"])


if __name__=="__main__":
    unittest.main()
