from fractions import Fraction as F
from pathlib import Path
import json
import unittest

from .hedge import game,grade,policies,verify


class TestMix(unittest.TestCase):
    def test_invalid(self):
        with self.assertRaises(ValueError):
            grade({"summary":[dict(items=[[1,1]],nodes={"1":[]})]})
        with self.assertRaises(ValueError):
            list(policies({1,2}))

    def test_full_duality(self):
        x=[[0,2],[1,0],[2,3]]
        p,w,v=game(x)
        self.assertEqual(p,[F(1,3),F(2,3),F()])
        self.assertEqual(w,[F(2,3),F(1,3)])
        self.assertEqual(v,F(2,3))
        with self.assertRaises(ValueError):
            verify(x,[1,0,0],w,v)
        with self.assertRaises(ValueError):
            verify(x,p,[0,1],v)

    def test_saved_pair(self):
        r=json.loads(Path(__file__).with_name("hedge.json").read_bytes())
        a,b=(r[d]["outcomes"][-1] for d in ["airline","retail"])
        self.assertEqual(a["development"]["candidates"],183)
        self.assertEqual(a["test_oracle"]["worst"],"2/3")
        self.assertEqual(b["development"]["candidates"],677)
        self.assertEqual(b["frozen_on_test"]["total"],"36/5")
        self.assertEqual(b["test_oracle"]["worst"],"0")
        self.assertEqual(b["development"]["worst"],"4/5")
