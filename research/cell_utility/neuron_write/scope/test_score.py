from unittest import TestCase,skipUnless
try:
    import torch
except ImportError:
    torch = None


@skipUnless(torch is not None,"requires pinned torch")
class Accounting(TestCase):
    def test_score(self):
        from .score import similarity,tally,lookup
        choices = similarity(torch.tensor([[.59,.56],[.61,.50],[.34,.52],[.1,.78]]))
        self.assertEqual(choices.tolist(),[-1,0,-1,1])
        x = torch.tensor([[0.,1.,3.],[1.,0.,0.],[0.,1.,0.],[1.,2.,0.]])
        c,new,old = torch.tensor([0,1,0,1]),torch.tensor([0,1]),torch.tensor([1,0])
        y = lookup(x,choices,new)
        self.assertTrue(torch.equal(x,y))
        picks = torch.tensor([0,1,-1,0])
        y = lookup(x,picks,new)
        self.assertEqual(y.argmax(1).tolist(),[0,1,1,0])
        self.assertEqual(y[0,0],4)
        r = tally(y,x,picks,"rewrite",c,new,old)
        self.assertEqual((r["correct"],r["conditional"],r["hits"],r["active"]),(2,2,2,3))
        self.assertEqual((r["preferred_old"],r["old_hits"],r["old_better"]),(3,2,2))
        protection = tally(y,x,picks,"near",c,new,old)
        self.assertEqual(protection["kept"],1)
        self.assertGreater(protection["sum_kl"],0)
        y[2,2] += .1
        with self.assertRaises(ValueError):
            tally(y,x,picks,"near",c,new,old)

    def test_requirements(self):
        from .score import qualify,KEEP
        a = {"registered":dict(count=100,hits=95),"rewrite":dict(count=100,hits=75)}
        a.update({k:dict(count=100,kept=95,sum_kl=.5) for k in KEEP})
        data = dict(main=a,adam=a)
        self.assertTrue(qualify(data)["complete"])
        a["similar"]["sum_kl"] += 1.e-6
        self.assertFalse(qualify(data)["complete"])
