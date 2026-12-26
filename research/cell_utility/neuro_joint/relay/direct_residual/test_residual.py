from fractions import Fraction as F
from unittest import TestCase

from ..direct_cache.wire import Prior
from ..direct_plane.replay import panel as original
from ..direct_process.test_process import sample
from ..direct_schur.exact import P
from .codec import OVERHEAD,refine,residual
from .replay import panel
from .wire import EXTRA,admit


class Refinement(TestCase):
    def test_cover(self):
        c = [F(0)]*P
        for r in (F(1,2**150),F(1,8),F(2**80)):
            radii = [r]*P
            for d in range(-254,255):
                x = d*r/254
                raw = residual([x]*P,c,radii)
                a,b = refine(raw,c,radii)
                self.assertTrue(abs(x-a[0])<=b[0]<=r/254)
                self.assertTrue(-r<=a[0]-b[0]<=a[0]+b[0]<=r)

    def test_bad_residual(self):
        for data in (bytes(16),bytes(18),bytes([128])+bytes(16)):
            with self.assertRaises(ValueError):
                refine(data,[F(0)]*17,[F(1)]*17)
        with self.assertRaises(ValueError):
            residual([F(2)]*17,[F(0)]*17,[F(1)]*17)

    def test_cost(self):
        self.assertEqual((EXTRA,OVERHEAD),(245,238))
        for margin,expected in ((244,(False,False)),(245,(True,False)),(482,(True,False)),(483,(True,True))):
            self.assertEqual(admit("previous",Prior(1,bytes(144)),2,[True]*7,2000,2000-margin),expected)
        self.assertEqual(admit("previous",Prior(1,bytes(144)),2,[False]+[True]*6,2000,1500),(False,False))

    def test_replay(self):
        tasks = sample()
        old,_ = original(tasks)
        data,_ = panel(tasks,old)
        for name in ("previous","random"):
            base = data[name+"_coarse"]
            fine = data[name+"_tight"]
            self.assertEqual(base["later"],old[name]["later"])
            self.assertTrue(any(x["new"] for x in fine["waves"]))
            for v,w in zip(base["waves"],fine["waves"],strict=True):
                self.assertEqual(v["bill"],w["bill"])
                self.assertEqual(v["candidate"],w["candidate"])
                self.assertLessEqual(w["train"],v["train"])
                if w["new"]:
                    self.assertLess(w["train"],0.)
