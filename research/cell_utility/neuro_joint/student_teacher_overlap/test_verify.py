from unittest import TestCase
from . import verify as a


class Laws(TestCase):
    def test_split(self):
        p,q=a.expand(([4,5],[5,4]),4,[1,-1],True)
        self.assertEqual(p[1],a.Q(4,9))
        self.assertEqual(q[-1],a.Q(4,9))
        active=tuple({i:v for i,v in x.items() if v} for x in (p,q))
        self.assertEqual(active,a.expand(([4,5],[5,4]),4,[1,-1],False))
        with self.assertRaises(ArithmeticError):
            a.expand(([4,5],[5,4]),4,[0,-1],True)
        with self.assertRaises(ArithmeticError):
            a.expand(([4,5],[5,4]),4,[1,0],False)
