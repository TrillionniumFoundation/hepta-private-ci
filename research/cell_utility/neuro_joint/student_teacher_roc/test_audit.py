from unittest import TestCase

from . import audit as a,curve as c


class Accounting(TestCase):
    def test_extreme(self):
        for p,q in ((0,0),(a.P,a.P),(a.P,0),(17,0),(23,22),(a.P//2,a.P//5)):
            self.assertEqual(a.opt(p,q),c.upper(p,q))
        self.assertRaises(KeyError,a.bound,[],[],[(99,99,6)])
