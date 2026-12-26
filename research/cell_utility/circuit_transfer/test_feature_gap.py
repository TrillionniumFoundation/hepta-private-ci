from fractions import Fraction as F
import json
import os
from pathlib import Path
import unittest

import numpy as np

import feature_gap as z
from feature_gap_fit import e,repair,design,project

HERE = Path(__file__).resolve().parent


class Factors(unittest.TestCase):
    def test_ceiling(self):
        x = np.array([[0,1]]*4+[[1,1]]*3+[[0,0]])
        y = np.array([0,0,1,3,2,2,3,3])
        _,__,s = z.ceiling(x,y,3)
        self.assertEqual(s,dict(missing=3,ceiling=4,ambiguity=1))
        _,__,rich = z.ceiling(np.column_stack((x,np.eye(len(x),dtype=int))),y,3)
        self.assertEqual(rich,dict(missing=3,ceiling=5,ambiguity=0))

    def test_training_repair(self):
        names = ["novel_"+str(i) for i in range(64)]
        old = {e.bin_name(n) for n in names}
        self.assertLess(len(old),64)
        a = repair(names)
        self.assertEqual(a,repair(reversed(names)))
        self.assertEqual(set(a.values()),set(range(64)))
        self.assertEqual(sum(a[n]!=e.bin_name(n) for n in names),64-len(old))
        with self.assertRaises(ValueError):
            repair(names+["one_more"])

    def test_causal(self):
        def data(label,content="status enabled"):
            return dict(task_id="synthetic",trial=0,reward_info={"reward":0},messages=[
                dict(role="assistant",tool_calls=[dict(name="A")]),
                dict(role="tool",requestor="assistant",content=content),
                dict(role="assistant",tool_calls=[dict(name=label)]),
                dict(role="tool",requestor="assistant",content="error"),dict(role="assistant")])
        a,b,c = [list(project(x,"gpt")) for x in (data("B"),data("C"),data("B","failure"))]
        self.assertTrue(np.array_equal(design(a,{})[0],design(b,{})[0]))
        x,y = design(a,{}),design(c,{})
        self.assertTrue(np.array_equal(x[0,:-64],y[0,:-64]))
        self.assertFalse(np.array_equal(x[0,-64:],y[0,-64:]))
        self.assertEqual(a[1].history,("A","B"))

    def test_ledger(self):
        data = json.loads((HERE/"feature_gap.json").read_bytes())
        self.assertTrue(data["primary"])
        for panel in data["panels"].values():
            for key,by_code in panel.items():
                for code,s in by_code.items():
                    v = {k:F(w) for k,w in s.items()}
                    self.assertEqual(v["n"],v["missing"]+v["ambiguity"]+v["distance"]+v["hits"])
                    self.assertEqual(v["hits"],F(by_code["base"]["hits"])+v["fixed"]-v["lost"])
                    self.assertTrue(0<=v["new_hits"]<=v["unknown"]-v["missing"])
                    if code!="base":
                        self.assertGreaterEqual(v["ceiling"],F(by_code["C" if "C" in code else "base"]["ceiling"]))

    def test_all_edges(self):
        data = json.loads((HERE/"feature_gap.json").read_bytes())
        for name,group in data["means"].items():
            for factor in "COT":
                for k,value in data["edges"][name][factor].items():
                    delta = sum(F(v[k])*(1 if factor in key else -1) for key,v in group.items())
                    self.assertEqual(delta/4,F(value))
        self.assertLess(F(data["edges"]["32/mixed"]["O"]["balanced"]),0)

    @unittest.skipUnless(os.getenv("TELE") and os.getenv("MODES72"),"requires public files")
    def test_reproduce(self):
        self.assertEqual(z.run(Path(os.environ["TELE"]),Path(os.environ["MODES72"])),
                         json.loads((HERE/"feature_gap.json").read_bytes()))


if __name__=="__main__":
    unittest.main()
