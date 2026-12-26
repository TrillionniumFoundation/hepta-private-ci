import json
import os
from pathlib import Path
import unittest

import numpy as np

from prefix import Q,root
from .bank import oracle,packet,run,refusals,safe,audit
from ..model import quant


class Bank(unittest.TestCase):
    def test_truncation_and_range(self):
        w = np.array([[1,-1],[0,0]],dtype=np.int64)
        x = np.array([[Q-1],[-Q],[Q]],dtype=np.int64)
        self.assertEqual(oracle(x,w).tolist(),[[0,0],[-1,1],[1,-1]])
        for a,b in [(x*2,w),(x,w*(8*Q+1)),
                    (np.full((1,64),Q),np.zeros((65,2),dtype=np.int64))]:
            with self.assertRaises(ValueError):
                oracle(a,b)

    def test_guards(self):
        x = np.zeros((2,4))
        w = np.zeros((5,2),dtype=np.int64)
        self.assertEqual(safe(x,w,False),2.)
        self.assertEqual(safe(x,w,True).tolist(),[3.5,3.5])
        close = np.array([[1,1],[1,3],[0,5]])
        mask,summary = audit(np.array([[2,0],[3,1],[1,4]])/Q,close,2.)
        self.assertEqual(mask.tolist(),[False,False,True])
        self.assertEqual(summary["changes"],2)
        self.assertEqual(summary["ties"],1)
        with self.assertRaises(ValueError):
            audit(close/Q,np.zeros_like(close),2.)

    def test_fold(self):
        rng = np.random.default_rng(1105)
        x = rng.normal(0,.04,(120,32))
        w = quant(rng.normal(0,.05,(33,53)))
        c = rng.uniform(-1,1,(53,30))
        h = rng.normal(0,.1,(32,30))
        real = ((x@w[:-1]+w[-1])/Q)@c + .5*(x@h)
        folded = quant((w/Q)@c+.5*np.vstack([h,np.zeros(30)]))
        good,_ = audit(real,oracle(quant(x),folded),safe(x,folded,True))
        self.assertTrue(good.all())
        frame = packet("combined",root("test"),quant(x),folded)
        self.assertEqual([p["offset"] for p in frame["blocks"]],[0,16])
        with self.assertRaises(ValueError):
            packet("staged",root("test"),quant(x),folded)

    def test_readback(self):
        data = json.loads(Path(__file__).with_name("results.json").read_bytes())
        source = json.loads(Path(__file__).parents[1].joinpath("results.json").read_bytes())
        n = source["decisions"]
        self.assertEqual(n,data["rows"])
        self.assertTrue(data["unguarded_pass"])
        self.assertEqual(data["comparisons"]["eligible"],n)
        self.assertEqual(data["comparisons"]["disagreements_released"],0)
        baseline = source["methods"]["combined"]
        self.assertEqual(data["comparisons"]["eligible_calls"],
            source["calls"]-baseline["errors"]["missed"]+baseline["errors"]["false_positive"])
        for name,log in data["loaded"].items():
            self.assertEqual(n,log["encoder_calls"])
            self.assertEqual(len(log["heads"]),len(log["widths"]))
            self.assertEqual(log["scalar_scores"],n*sum(log["widths"]))
            self.assertEqual(log["parameters"],(321 if name=="gate" else 1025)*sum(log["widths"]))

    def test_driver(self):
        binary = Path(os.environ.get("CELL_BIN",""))/"method-bank"
        if not binary.is_file():
            self.skipTest("build the native method-bank first")
        w = np.zeros((1025,30),dtype=np.int64)
        w[0] = np.arange(30)-15
        w[-1] = np.arange(30)
        x = np.zeros((4,1024),dtype=np.int64)
        x[:,0] = [Q-1,Q//2,-Q,0]
        z,s = run(binary,"combined",root("sample"),x,w)
        self.assertEqual(z[0,0],-14)
        self.assertEqual(s["encoder_calls"],4)
        self.assertEqual(refusals(binary,w),7)
