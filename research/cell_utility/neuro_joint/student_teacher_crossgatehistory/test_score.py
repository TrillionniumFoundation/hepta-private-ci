from fractions import Fraction as F
import unittest
from . import score as s


class Net(unittest.TestCase):
    def test_decomposition(self):
        for n in range(6):
            for z in range(9):
                for f in range(6):
                    u,v,c = s.split(F(n,10),F(z,10),F(f,5))
                    self.assertTrue(0<=v<=u and c>=0)
                    self.assertEqual(v-c,F(f*(4*n-z),50))

    def test_veto(self):
        tab = {k:{"local":{"saving":F(0)}} for k in s.prev.CONTROLS}
        tab[s.PRIMARY] = {"local":{"saving":F(1,3)}}
        self.assertTrue(s.judge(tab)["strong"])
        tab["0/gpt"]["local"]["saving"] = F(1,3)
        self.assertFalse(s.judge(tab)["strong"])
