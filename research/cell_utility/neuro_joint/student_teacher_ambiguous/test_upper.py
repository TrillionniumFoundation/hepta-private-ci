from unittest import TestCase
from . import upper as u


class Flow(TestCase):
    def test_products(self):
        p=u.S//4
        self.assertEqual(u.convolution([p,3*p],[p,2*p,p]),[p//4,5*p//4,7*p//4,3*p//4])

    def test_outward(self):
        g=u.G
        records=([g//2]*2,[[i*g]*2 for i in (3,2,1)])
        flow=(g//4,g//2,g//8)
        self.assertEqual(u.totals(records,4,flow,True),5*g//8)
        self.assertEqual(u.totals(records,4,flow,False),11*g//8)
