from unittest import TestCase
from . import replay as p


class Accounting(TestCase):
    def test_double(self):
        first=[1,3,5]+[2]*29
        latter=[1,3,4,5,2]+[0]*27
        reported=p.accounting(p.np.array(first+latter))
        self.assertEqual(reported["double"],1)
        self.assertEqual(reported["probe"],7)
        self.assertEqual(reported["periods_open"],1)
        self.assertEqual(reported["retry_wire"],5*145)
        self.assertEqual(reported["wire"],37*145)
        self.assertEqual(reported["retry_active"],1)

    def test_cap(self):
        with self.assertRaises(ValueError):
            p.accounting(p.np.array([1]*9+[0]*23+[1]*8+[0]*24))

    def test_no_wait(self):
        with self.assertRaises(ValueError):
            p.accounting(p.np.array([1,3]+[2]*62))
