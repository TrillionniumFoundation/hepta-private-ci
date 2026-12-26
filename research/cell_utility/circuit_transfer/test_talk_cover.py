import json
import os
from pathlib import Path
import unittest

import numpy as np

from talk_cover import (BITS,BUDGETS,MASK,OPTIONS,SUBSET,budget,coverage,diagnostics,
                        example,rank_only,solve_joint)
from talk_cover_run import run
from talk_data import HERE
from talk_design import D,code


class Sets(unittest.TestCase):
    def test_not_nested(self):
        result = example()
        self.assertEqual(result["best"],[3,60,63])
        self.assertEqual(result["top"],[12,60,63])
        self.assertFalse(result["best"][0] & result["best"][1])

    def test_direct(self):
        rng = np.random.default_rng(203)
        x = rng.normal(size=(80,D))
        x[:,-1] = 1
        y = rng.integers(0,512,size=len(x))
        w = solve_joint(x,y)
        d = diagnostics(x,BITS[y],w)
        self.assertEqual(d["checked"],246)
        np.testing.assert_allclose((x@w).sum(axis=1),1,atol=1e-10)
        np.testing.assert_array_equal(code(BITS),MASK)

    def test_transform(self):
        eye = np.eye(len(MASK))
        self.assertTrue(np.array_equal(coverage(eye),SUBSET))
        values = np.random.default_rng(22).integers(-5,6,size=(100,len(MASK)))
        a,b = coverage(values),values@SUBSET
        np.testing.assert_array_equal(a,b)
        for j in BUDGETS:
            np.testing.assert_array_equal(budget(a,j),budget(b,j))
            c = np.zeros((10,len(MASK)))
            self.assertEqual(budget(c,j)[0],OPTIONS[j][0])
            self.assertEqual(rank_only(c@BITS,j)[0],OPTIONS[j][0])

    def test_report(self):
        before = json.loads((HERE/"talk_set.json").read_bytes())
        report = json.loads((HERE/"talk_cover.json").read_bytes())
        for k,v in report["main"].items():
            self.assertEqual(v["check"]["checked"],246)
            for name,a in v["models"].items():
                for b in ("2","4","6"):
                    row = a["budget"][b]
                    self.assertEqual(row["all"]-row["reference"],row["recovered"]-row["lost"])
                    self.assertEqual(row["all"]-row["active"], before[k]["test"]["empty"])
                    if name=="set" or name.startswith("bp"):
                        prev = name if name=="set" else "bp48_"+name[2:]
                        f = before[k]["scores"][prev]["all"]
                        self.assertEqual(a["exact"],f["exact"])
                        self.assertEqual(row["all"],f["covered"][b][0])
            c = report["control"][k]
            self.assertEqual(c["bounds"]["n"],4675)
            self.assertEqual(c["bounds"]["distinct_targets"],10819)

    @unittest.skipUnless(os.environ.get("TALK_CACHE"),"TicketTalk")
    def test_replay(self):
        result,_ = run(Path(os.environ["TALK_CACHE"]))
        self.assertEqual(result,json.loads((HERE/"talk_cover.json").read_bytes()))
