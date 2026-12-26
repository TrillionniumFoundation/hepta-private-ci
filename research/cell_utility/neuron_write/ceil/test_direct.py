import importlib.util
from fractions import Fraction
import unittest


@unittest.skipUnless(importlib.util.find_spec("torch"),"requires torch")
class OutputTest(unittest.TestCase):
    def test_least(self):
        import torch
        from .direct import ceiling
        pos = torch.logspace(-149,21,171,base=2,dtype=torch.float32)
        inside = torch.nextafter(pos,torch.zeros_like(pos))
        outside = torch.nextafter(pos,torch.full_like(pos,torch.inf))
        rng = torch.Generator().manual_seed(4595)
        mix = torch.rand(8192,generator=rng)*2**torch.randint(-145,23,(8192,),generator=rng).float()
        x = torch.cat((pos,inside,outside,mix,torch.tensor([0.,2.**22])))
        x = torch.cat((x,-x))
        z = ceiling(x)
        prev = torch.nextafter(z,torch.full_like(z,-torch.inf))
        for a,b,c in zip(x.tolist(),z.tolist(),prev.tolist(),strict=True):
            self.assertTrue(Fraction(c)<Fraction(a)+1<=Fraction(b))
        for bad in (float("nan"),float("inf"),2**23):
            with self.assertRaises(ValueError):
                ceiling(torch.tensor([bad],dtype=torch.float32))

    def test_selective(self):
        import torch
        from .direct import intervene
        x = torch.tensor([[2.**-28,-1.,0.],[2.,6.,5.],[1.,1.,1.]])
        for mode in (False,True):
            z = intervene(x,torch.tensor([1,0,-1]),torch.tensor([1,2]),mode)
            self.assertTrue(torch.equal(z[1:],x[1:]))
            self.assertGreaterEqual(Fraction(float(z[0,2]))-Fraction(float(z[0,:2].max())),1)
            if not mode:
                self.assertGreater(float(z[0,2]),1.)
                self.assertTrue(torch.equal(x[:,:2],z[:,:2]))
