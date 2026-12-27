"""Gradient, score, integrity, and optional complete rerun tests."""
from pathlib import Path
import json
import os
import tempfile
import unittest
import numpy as np
import menu_objective as obj


class Objectives(unittest.TestCase):
    def test_gradient(self):
        rng = np.random.default_rng(291)
        x = rng.normal(size=(9,4))
        x[:,-1] = 1.
        y = rng.integers(0,3,9)
        for kind in obj.LOSS:
            w = [rng.normal(size=s) for s in ((4,5),(5,3),3)]
            v,g = obj.loss(w,x,y,kind)
            self.assertTrue(np.isfinite(v))
            for a,b in zip(w,g,strict=True):
                for idx in np.ndindex(a.shape):
                    orig = a[idx]
                    step = 1e-5
                    a[idx] = orig + step
                    plus = obj.loss(w,x,y,kind)[0]
                    a[idx] = orig - step
                    minus = obj.loss(w,x,y,kind)[0]
                    a[idx] = orig
                    self.assertAlmostEqual(float(b[idx]),float((plus-minus)/(2*step)),delta=2e-8)

    def test_scores(self):
        root = obj.m.HOME
        new = json.loads((root/"menu_objective.json").read_bytes())
        old = json.loads((root/"menu_three.json").read_bytes())
        other = json.loads((root/"review190.json").read_bytes())
        self.assertEqual(len(new["scores"]),180)
        self.assertEqual(new["decisions"],417600)
        self.assertFalse(new["production"] or new["settlement"])
        for k,v in new["scores"].items():
            mode,feature,init,loss,route = k.split("/")
            self.assertTrue(len(v)==10 and all(type(i) is int and 0<=i<=232 for i in v))
            if (init,loss)==("zero","ridge"):
                self.assertEqual(v,old["results"][mode][feature]["scores"]["adam_"+route])
            if (mode,init,loss,route)==("msq","column","ce","flat"):
                self.assertEqual(sum(v[4:]),other["scores"][feature+"_center_15_7_bp"])

    @unittest.skipUnless(os.getenv("MENU183") and os.getenv("MENU191"),"public inputs")
    def test_all(self):
        with tempfile.TemporaryDirectory() as d:
            saved = Path(d)/"actions.json"
            out = obj.report(Path(os.environ["MENU183"]),Path(os.environ["MENU191"]),saved)
            self.assertEqual(out,json.loads((obj.m.HOME/"menu_objective.json").read_bytes()))
            self.assertEqual(obj.m.digest(json.loads(saved.read_bytes())),out["digest"])


if __name__=="__main__":
    unittest.main()
