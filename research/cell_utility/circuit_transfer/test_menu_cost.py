"""Exact small-cluster reference, stored rechecks and linear normal equations."""
import json
import os
from pathlib import Path
from itertools import product
import unittest
import numpy as np
import menu_cost_check as ref

c = ref.c


class Cost(unittest.TestCase):
    def test_paired(self):
        for d in ([3,-2,0,-2,1],[0,0],[1,2,3,4,5],[-3,0]):
            n = sum(abs(sum(u*s for u,s in zip(d,sign)))>=abs(sum(d)) for sign in product((-1,1),repeat=len(d)))
            v = c.paired(d)
            self.assertEqual(n*v["total"],v["tail"]*2**len(d))

    def test_identity(self):
        rng = np.random.default_rng(611)
        x = rng.normal(size=(45,14))
        x[:,-2:] = x[:,:2]
        z = ref.check_head(x,rng.integers(0,5,45),np.arange(45),5)
        self.assertGreater(z["gap"],0)

    def test_measurements(self):
        saved = ref.saved()
        self.assertEqual(len(saved["result"]),4)
        self.assertEqual(len(c.METHODS),19)
        self.assertEqual(c.quartiles(list(range(1,11))),[3,5.5,8])
        with self.assertRaises(ValueError):
            c.quartiles([0]+[1]*9)

    @unittest.skipUnless(os.getenv("COST_ACTIONS"),"local sealed choices")
    def test_seal(self):
        actual = ref.audit(*(Path(os.environ[k]) for k in ("MENU183","MENU191","COST_ACTIONS")))
        expected = json.loads((c.m.HOME/"menu_cost_gap.json").read_bytes())
        for name,report in actual.items():
            self.assertEqual(report["changed"],expected[name]["changed"])
            for k in ("domain","intent"):
                self.assertAlmostEqual(report[k]["gap"],expected[name][k]["gap"],delta=1e-9)
