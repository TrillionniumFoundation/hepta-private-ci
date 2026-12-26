from unittest import TestCase
from . import recheck as a


class Edits(TestCase):
    def test_apply(self):
        x=[0]*64
        y=a.apply(x,[[0,1],[63,-2]],2,True)
        self.assertEqual(x,[0]*64)
        self.assertEqual(y,[1]+[0]*62+[-2])

    def test_copy(self):
        total=a.a.a.T**2
        z=[0]*64
        z[42]=2
        weights=[0]*64
        weights[42]=total//3
        weights[41]=total-weights[42]
        laws={"hh":(False,weights)}
        self.assertTrue(a.a.repeat(laws,z,9,17)["hh"]>a.v.R//4)
        self.assertEqual(a.a.repeat(laws,z,9,19)["hh"],0)
