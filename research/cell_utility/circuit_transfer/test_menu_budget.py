from pathlib import Path
import os
import json
import unittest
import numpy as np
import menu_budget as b


class Queries(unittest.TestCase):
    def test_never_repeat_or_overspend(self):
        calls = []
        def answer(i,g):
            calls.append((i,g))
            return i==1
        trials = [(1,0,3,1,0),(1,1,4,1,1),(2,0,0,1,0),(3,0,1,1,0)]
        self.assertEqual(b.acquire(trials,"source",answer,0),[])
        self.assertEqual(b.acquire(trials,"source",answer,2),[[1,0,1],[2,0,0]])
        self.assertEqual(calls,[(1,0),(2,0)])
        self.assertEqual(b.sequence(trials,"rank")[0],(2,0))

    def test_source_positions(self):
        prop = np.array([[0,1],[0,2],[3,3],[3,2]])
        owners = np.array([0,0,1,2,2])
        home = np.array([0,0,1,1])
        ok = np.array([False,False,False,True])
        rows = b.candidates(prop,owners,home,ok,np.ones_like(prop))
        self.assertEqual(b.sequence(rows[0],"source"),[(1,0)])
        self.assertEqual(b.sequence(rows[1],"source"),[(2,2)])
        self.assertEqual(rows[1][0][3],2)
        self.assertEqual(rows[2:], [[],[]])

    def test_accounting(self):
        d = json.loads(Path(__file__).with_name("menu_budget.json").read_bytes())
        self.assertFalse(d["production"] or d["settlement"] or d["passed"])
        self.assertEqual(d["random"]["32"],[191,"214",249])
        self.assertEqual(d["rows"]["rank"]["32"]["correct"],209)
        for rule,steps in d["rows"].items():
            self.assertEqual(steps["1000"]["hits"],53)
            for step,v in steps.items():
                self.assertLessEqual(v["contacts"],4*int(step))
                self.assertEqual(sum(v["at"]),v["correct"]-211)
                self.assertEqual(v["added"]-v["lost"],v["correct"]-211)
                self.assertEqual(v["net_cents"],[(v["correct"]-211)*100-v["contacts"]*c for c in d["prices"]])

    @unittest.skipUnless(os.getenv("MENU183"),"public records")
    def test_material(self):
        d = b.report(Path(os.environ["MENU183"]))
        self.assertEqual(b.m.encode(d)+b"\n",Path(__file__).with_name("menu_budget.json").read_bytes())
        if os.getenv("BUDGET185"):
            self.assertEqual(b.sha256(Path(os.environ["BUDGET185"]).read_bytes()).hexdigest(),d["receipt"])
