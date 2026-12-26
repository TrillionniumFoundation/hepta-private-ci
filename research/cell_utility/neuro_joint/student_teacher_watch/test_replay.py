from unittest import TestCase

from . import replay as x


class Handoff(TestCase):
    def test_both(self):
        u=x.uses(x.np.array(([1]+[2]*8+[0]*23)*2),32)
        self.assertEqual(u["openings"],2)
        self.assertEqual(u["episodes"],1)
        self.assertEqual(u["probe"],2)
        self.assertEqual(u["wire"],18*145)

    def test_disabled(self):
        u=x.uses(x.np.array([1]*8+[0]*56),64)
        self.assertEqual(u["episodes"],0)
        self.assertEqual(u["probe"],8)

    def test_illegal(self):
        with self.assertRaises(ArithmeticError):
            x.uses(x.np.array([1,2,0,2]+[0]*60),64)
