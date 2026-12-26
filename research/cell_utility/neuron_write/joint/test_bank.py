from importlib.util import find_spec
from types import SimpleNamespace as Box
import unittest


@unittest.skipUnless(find_spec("torch"), "optional Torch")
class Bank(unittest.TestCase):
    def test_real_projection_and_rollback(self):
        import torch
        from .bank import install, Panel
        torch.set_num_threads(1)
        torch.manual_seed(20261225)
        u = torch.nn.Linear(128,512).requires_grad_(False)
        v = torch.nn.Linear(512,128).requires_grad_(False)
        mlp = Box(dense_h_to_4h=u, dense_4h_to_h=v)
        net = Box(gpt_neox=Box(layers=[None]*5+[Box(mlp=mlp)],
            final_layer_norm=torch.nn.Identity()), embed_out=torch.nn.Identity())
        x = torch.randn(10,128)
        def apply():
            return mlp.dense_4h_to_h(torch.nn.functional.gelu(mlp.dense_h_to_4h(x)))
        p = Panel(x,apply(),None)
        m = torch.randn(6,257)*.01
        with self.assertRaisesRegex(RuntimeError, "interrupt"):
            with install(net,m):
                self.assertTrue(torch.allclose(apply(),p.predict(net,m),atol=1e-6))
                raise RuntimeError("interrupt")
        self.assertIs(u,mlp.dense_h_to_4h)
        self.assertIs(v,mlp.dense_4h_to_h)
        self.assertTrue(torch.equal(p.base,apply()))

    def test_view(self):
        import torch
        from .bank import Panel, view
        t = torch.arange(36)
        p = Panel(t,t,t)
        for i in range(6):
            joint = view(p,i).x.tolist()
            self.assertEqual(sorted(joint),list(range(36)))
            self.assertEqual(joint[:4],list(range(4*i,4*i+4)))
            self.assertEqual(view(p,i,True).x.tolist(),joint[:4]+joint[-12:])
