import json
import os
from pathlib import Path
import unittest
import scan82 as s


class Branches(unittest.TestCase):
    def setUp(self):
        self.saved = json.loads((s.HERE/"scan82.json").read_bytes())
        self.refs = json.loads((s.HERE/"snap82.json").read_bytes())

    def test_results(self):
        for v,q in zip(self.saved["scans"],((5907,5903,6,30,208289),(434,432,4,12,80787)),strict=True):
            self.assertEqual(tuple(v[k] for k in ("heads","different","moves","bodies","bytes")),q)
            self.assertNotEqual(v["start"],v["end"])
        p = self.saved["reported"]
        self.assertEqual((p["ceiling"],p["fresh"],p["independent"],p["declared"]),(31,0,0,471))
        self.assertFalse(p["authorized"] or self.saved["production"])
        self.assertEqual(self.saved["pilot"]["shift"],[9,6,-107102000])
        self.assertEqual(self.saved["pilot"]["untrusted"],[1280,0,None])

    def test_delta_headers(self):
        for r in self.refs:
            self.assertEqual(len(r["sweep"]["moves"]),len(r["changes"]))
            self.assertEqual(len(set(v[0] for v in r["sweep"]["moves"])),len(r["changes"]))
            self.assertTrue(all(p["paths"]<300 and p["status"]=="ahead" for p in r["changes"]))

    @unittest.skipUnless(os.getenv("SCAN82"),"requires published snapshots")
    def test_material(self):
        self.assertEqual(s.run(Path(os.environ["SCAN82"])),self.saved)

    @unittest.skipUnless(os.getenv("BRANCH82"),"requires contemporaneous page lists")
    def test_captured(self):
        for n,v in enumerate(self.saved["scans"]):
            rows = (Path(os.environ["BRANCH82"])/("list"+str(n))).read_text().splitlines()
            pairs = [x.split("\trefs/heads/") for x in rows]
            self.assertEqual(len(pairs),v["heads"])
            self.assertEqual(s.fold({k:h for h,k in pairs}),v["end"])


if __name__=="__main__":
    unittest.main()
