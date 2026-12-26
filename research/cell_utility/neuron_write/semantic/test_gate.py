from importlib.util import find_spec
from unittest import TestCase,skipUnless


@skipUnless(find_spec("torch"),"requires torch")
class Gate(TestCase):
    def test_thresholds(self):
        import torch
        from .gate import choose
        s = torch.zeros(6,114)
        s[:,7] = torch.tensor([.54,.56,.8,.8,.8,.8])
        s[2,105] = .79
        s[3,9] = .8
        lit = torch.zeros(6,6,dtype=torch.bool)
        lit[4:,0] = True
        x = choose(s,lit,[True]*5+[False])
        self.assertEqual(x.nonzero().tolist(),[[1,1],[4,0]])

    def test_words(self):
        from .gate import dot,words
        self.assertEqual(dot(words("sky sky green"),words("green sky sky")),1)
        self.assertLess(dot(words("sky green"),words("sky green grass")),.85)
        self.assertEqual(dot(words("sky blue"),words("?")),0)
