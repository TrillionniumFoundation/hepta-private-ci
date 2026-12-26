import unittest

try:
    import torch
except ImportError:
    torch = None


@unittest.skipIf(torch is None,"run in pinned CPU torch interpreter")
class GateTests(unittest.TestCase):
    def test_position_and_collision(self):
        from .gate import Gate
        x = torch.arange(8).view(1,8,1)
        mask = torch.ones(1,8,dtype=torch.long)
        k = x[:,1:4,:]
        g = Gate(-1,[k],torch.zeros(1),True)
        self.assertEqual(g.accept(x,mask).nonzero().tolist(),[[0,3,0]])
        self.assertFalse(g.accept(x,mask,True).any())
        self.assertFalse(Gate(-1,[k,k],torch.zeros(2),True).accept(x,mask).any())
        self.assertFalse(Gate(-1,[x[:,:2]*0],torch.zeros(1),True).accept(x,mask).any())

    def test_lipschitz(self):
        from .gate import distance
        rng = torch.Generator().manual_seed(4)
        p,x,e = [torch.randn(n,4,12,generator=rng,dtype=torch.double) for n in (4,50,50)]
        drift = (distance(x+e,p)-distance(x,p)).abs()
        self.assertTrue(torch.all(drift<=e.norm(dim=-1).amax(-1)+1.e-10))

    def test_no_future(self):
        from .gate import windows
        x = torch.arange(60).view(2,10,3)
        self.assertTrue(torch.equal(windows(x,5)[:,:6],windows(x[:,:6],5)))
        self.assertEqual(windows(x,5)[1,-1].tolist(),x[1,-5:].tolist())
