from fractions import Fraction as Q
import json
import os
from pathlib import Path
import unittest

import numpy as np

import reuse_score as s
from reuse_score import r,l


class Study(unittest.TestCase):
    def setUp(self):
        self.scores = json.loads((l.HERE/"reuse_score.json").read_bytes())

    def test_rates(self):
        a = self.scores["items"]
        self.assertEqual(len(a),72)
        self.assertEqual(self.scores["summary"],s.summary(a))
        self.assertFalse(self.scores["passed"] or self.scores["production"])
        levels = self.scores["summary"]
        self.assertEqual([levels[k]["totals"]["absent"] for k in ("8","32","128")],[14560,11305,10230])
        for stats in levels.values():
            self.assertEqual(stats["totals"]["rows"],49163)
            self.assertTrue(all(c[2]==0 for c in stats["counts"].values()))
            self.assertGreater(Q(stats["means"]["raw"]),Q(stats["means"]["skip"]))
        large = levels["128"]
        self.assertEqual(large["counts"]["raw"],[13468,11941,0])
        for row in large["blocks"].values():
            for ref in ("fresh","frozen","raw","warm"):
                self.assertLess(Q(row["hidden"]),Q(row[ref]))
        self.assertEqual(large["contrasts"]["hidden-random"][:2],[5,0])

    def test_source_kept(self):
        a = self.scores["items"]
        for name,b in a.items():
            t,i,n,p = name.split("/")
            self.assertEqual(b["score"]["origin"],a[f"{t}/{i}/8/{p}"]["score"]["origin"])

    def test_timing(self):
        from reuse_times import compute,amortized
        v = json.loads((l.HERE/"reuse_clock.json").read_bytes())
        ref = json.loads((l.HERE/"reuse_times.json").read_bytes())
        self.assertEqual(compute(v["data"]),ref)
        self.assertEqual(ref["groups"]["128"]["minimum"]["hidden/raw"],[109,109])
        self.assertEqual(amortized(100,2,12),11)
        self.assertIsNone(amortized(100,12,12))
        v["data"][0]["groups"]["mms_issue/gpt"]["parent"][0] = -8
        with self.assertRaises(ValueError):
            compute(v["data"])

    def test_one_episode_one_vote(self):
        row = r.counts(np.array([0,2,2,1]),np.array([1,3]),np.array([0,0,0,1]))
        self.assertEqual(row[:4],["2/3",2,1,1])

    @unittest.skipUnless(os.getenv("SHOW80"),"four simulated public tapes")
    def test_inputs(self):
        tape = r.load_public(Path(os.environ["SHOW80"])/"pub80a")
        for t in s.TOPICS:
            for i in (0,1):
                a = r.source(tape,t,i,128)
                target = r.TARGETS[1-i]
                original = tape["examples"].pop(target)
                try:
                    b = r.source(tape,t,i,128)
                finally:
                    tape["examples"][target] = original
                self.assertEqual((a.names,a.mapping),(b.names,b.mapping))
                np.testing.assert_array_equal(a.x,b.x)
                np.testing.assert_array_equal(a.y,b.y)

    @unittest.skipUnless(os.getenv("SHOW80"),"four simulated public tapes")
    def test_replay(self):
        self.assertEqual(s.run(Path(os.environ["SHOW80"])),self.scores)


if __name__=="__main__":
    unittest.main()
