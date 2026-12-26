from unittest import TestCase,skipUnless

try:
    import torch
except ImportError:
    torch = None


@skipUnless(torch is not None,"requires Torch")
class Cost(TestCase):
    def test_boundaries(self):
        from .score import flags
        a = dict(count=100,hits=75,failed=0,short=0)
        b = dict(count=100,kept=95,sum_kl=.5,failed=0,short=0)
        row = {"rewrite":a,"near":b}
        self.assertTrue(all(flags(row).values()))
        self.assertFalse(flags(row,dict(rewrite=dict(hits=76),near=b))["rewrite"])
        a["failed"] += 1
        b["sum_kl"] += .00001
        self.assertFalse(any(flags(row).values()))

    def test_components(self):
        from .score import account,ALL
        def t(x):
            return dict(cpu_ms=x,wall_ms=2*x)
        q = {m:t(1) for m in ALL if m!="raise"}
        q.update(affine=t(2),direction=t(3),registration=t(7),adam32=t(9))
        steps = {unit:dict.fromkeys((*ALL,"tokens","gate","trunk"),factor)
                 for unit,factor in (("cpu_ms",1),("wall_ms",2))}
        result = account({"banks":[q]},steps)
        self.assertEqual(result["cpu_ms"]["methods"]["sparse"],dict(fit=6,intervention=1,total=17))
        self.assertEqual(result["wall_ms"]["methods"]["raise"]["total"],22)
        self.assertTrue(result["wall_ms"]["faster"]["adam32"])
        self.assertFalse(result["wall_ms"]["faster"]["adam1"])

    def test_scatter(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        from .score import apply
        p = SimpleNamespace(base=torch.ones((3,3)),original=2*torch.ones((3,3)))
        main = torch.eye(3)
        ids = torch.tensor([0,-1,2])
        cols = torch.arange(3)
        with patch("neuron_write.solve.final",side_effect=lambda n,x:2*x):
            out,s,failed = apply(None,p,ids,cols,main,{},dict(adam1=main),"adam1")
            self.assertIsNone(s)
            self.assertFalse(failed.any())
            self.assertTrue(torch.equal(out,p.original+torch.diag(torch.tensor([16.,0.,16.]))))
            self.assertTrue(torch.equal(p.original,torch.full_like(out,2)))
