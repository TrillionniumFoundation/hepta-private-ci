from unittest import TestCase
from fractions import Fraction as F
from .orders import draws
from .report import tail
from .judge import route


class Trial(TestCase):
    def test_null(self):
        self.assertEqual(list(draws(21,"test","zero",None)),[])
        f,r=list(draws(21,"test","old",None))
        self.assertEqual(f[0],r[0][::-1])

    def test_tail(self):
        self.assertGreater(F(tail(64,39,21)[-1]),F(1,20))
        self.assertLess(F(tail(64,40,21)[-1]),F(1,20))
        self.assertEqual(F(tail(64,0,21)[-1]),1)

    def test_threshold(self):
        waiting=([],bytes(234),None)
        ready=([1],bytes(1000),None)
        self.assertEqual(route((10,20),[waiting,ready],"count",117),(20,1))
        self.assertEqual(route((10,20),[waiting,waiting,ready],"count",117),(10,2))
        self.assertEqual(route((10,20),[waiting,ready],"short",1),(10,1))
        self.assertEqual(route((10,20),[waiting,ready],"long",1),(20,1))
