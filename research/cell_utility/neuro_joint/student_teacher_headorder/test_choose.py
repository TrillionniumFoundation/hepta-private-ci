import unittest

import numpy as np

from . import score as b

a=b.a


class Plans(unittest.TestCase):
    def test_zero_fixture(self):
        cases=a.allocation(bytes(32))
        self.assertEqual(len(cases),193)
        for i in range(64):
            x,y,z=cases[1+3*i:4+3*i]
            self.assertEqual(x[0],z[0])
            self.assertEqual(y[1:],z[1:])
            self.assertEqual(sorted(z[0]),sorted(cases[0][0]))

    def test_prefix(self):
        m=np.zeros((72,3,a.s.w.SIZE),np.int64)
        m[:,:,0]=np.arange(216).reshape(72,3)
        slots=list(range(1,25))*3
        for args in a.draws(bytes(32),0):
            single,branch,route,_=a.changes(m,slots,*args)
            self.assertEqual(single.shape,(217,a.s.w.SIZE))
            self.assertEqual(len(route),220)
            np.testing.assert_array_equal(branch[:4].sum(axis=0),single[0])
            np.testing.assert_array_equal(branch[4:].sum(axis=0),0)

    def test_lower(self):
        self.assertEqual(b.lower(0),0)
        self.assertLessEqual(60*b.lower(64)**64,10**(9*64))
        self.assertGreater(60*(b.lower(64)+1)**64,10**(9*64))
