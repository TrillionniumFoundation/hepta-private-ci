from fractions import Fraction as F
import json
import os
from pathlib import Path
import unittest

import symbol_score as study


class Score(unittest.TestCase):
    def setUp(self):
        self.d = json.loads((study.HERE/"symbol_score.json").read_bytes())

    def test_scale(self):
        self.assertFalse(self.d["passed"] or self.d["production"])
        self.assertEqual(len(self.d["panels"]),4)
        for panel in self.d["panels"]:
            self.assertEqual(len(panel["result"]),180)
            for bands in (1,4):
                n = sum(panel["result"]["%d/%d/15"%(i,bands)][4] for i in range(6))
                self.assertEqual(panel["corpus"]["n"],n)
                for i in range(6):
                    base = panel["result"]["%d/%d/15"%(i,bands)]
                    for m in range(1,16):
                        p,h,up,down,total = panel["result"]["%d/%d/%d"%(i,bands,m)]
                        self.assertEqual(h+up-down,base[1])
                        self.assertEqual(total,base[4])
                        self.assertTrue(0<=F(p)<=1 and h>=down>=0 and total-h>=up>=0)

    def test_comparisons(self):
        self.assertEqual(study.report(self.d["panels"])["summary"],self.d["summary"])
        for k,total,good,wins,drops in (("32",12715,40,18,[46,50,36]),
                                       ("128",13064,30,11,[46,56,72])):
            rows = self.d["summary"][k]
            self.assertEqual(sum(r["full"][0] for r in rows),total)
            self.assertEqual(sum(r["monotone"] for r in rows),good)
            self.assertEqual(sum(F(x)>0 for r in rows for x in r["changed"]),wins)
            self.assertEqual([sum(r["drops"][j] for r in rows) for j in range(3)],drops)
            self.assertTrue(all(not r["wins"] and r["miss"] for r in rows))
        self.assertEqual(sum(r["minus"][2][0] for r in self.d["summary"]["128"]),13340)

    @unittest.skipUnless(os.getenv("SHOW80"),"requires public projection")
    def test_rebuild(self):
        self.assertEqual(study.run(Path(os.environ["SHOW80"])),self.d)

    @unittest.skipUnless(os.getenv("TELE") and os.getenv("MODES72"),"requires public originals")
    def test_panels(self):
        for panel in self.d["panels"]:
            v = panel["corpus"]
            item = study.tape.export(Path(os.environ["TELE"]),Path(os.environ["MODES72"]),
                                     v["domain"],v["mode"])
            self.assertEqual(study.tape.identify(item),v)


if __name__=="__main__":
    unittest.main()
