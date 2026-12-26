from unittest import TestCase,skipUnless
try:
    import torch
except ImportError:
    torch = None


@skipUnless(torch is not None,"requires Torch")
class Search(TestCase):
    def test_active(self):
        from .radial import amplitude,gap
        t = torch.tensor([0,0,0,0,1])
        def f(x):
            return torch.stack([x*torch.tensor([1.,0.,0.,.01,-1.])+torch.tensor([-1.,3.,0.,0.,4.]),
                                torch.zeros(5)],1)
        a,ok = amplitude(f,t)
        self.assertEqual(ok.tolist(),[True,True,False,True,True])
        self.assertEqual(a[1:3].tolist(),[0.,0.])
        truth = torch.tensor([2.0001,0,0,100.01,5.0001])
        self.assertLess(float(torch.max(torch.abs(a-truth))),.032)
        self.assertGreaterEqual(float(gap(f(a),t)[ok].min()),1.0001)

    def test_disjoint(self):
        from .radial import amplitude,gap
        t = torch.tensor([1])
        def f(x):
            return torch.stack((0*x,torch.where((x>=2)&(x<3)|(x>=7),2.,0.)),1)
        a,ok = amplitude(f,t)
        self.assertTrue(bool(ok.item()))
        self.assertGreaterEqual(gap(f(a),t).item(),1.)
