from unittest import TestCase
from fractions import Fraction as F
from .signal import needed,noisy


class Accuracy(TestCase):
    def test_boundary(self):
        example={0:(2,-3),1:(-3,2),2:(-4,-4)}
        bound=needed(example)
        self.assertEqual(bound["deterministic"],["3/5",0,1])
        self.assertEqual(noisy(example,F(3,5))["cap"],"0")
        l=F(bound["lower"]["accuracy"])
        h=F(bound["upper"]["accuracy"])
        self.assertTrue(l<=F(3,5)<h and h-l<=F(1,2**24))

    def test_mixture_helps(self):
        source={0:(5,-15),1:(-8,6),2:(2,-3)}
        result=needed(source)
        self.assertEqual(result["perfect"],5)
        self.assertLessEqual(F(result["lower"]["accuracy"]),F(result["deterministic"][0]))

    def test_impossible(self):
        result=needed({0:(-1,8),1:(0,3),2:(0,-1)})
        self.assertEqual(result["perfect"],0)
        self.assertNotIn("upper",result)
