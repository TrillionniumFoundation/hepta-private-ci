from unittest import TestCase
from . import replay as r


class Scenarios(TestCase):
    def test_mutation(self):
        p=r.np.full((128,48),19599,dtype=r.np.uint16)
        own=r.np.zeros_like(p,dtype=r.np.uint8)
        left=p.copy()
        for collision in (False,True):
            seen,fn=r.reader(p,own,r.np.ones(128),64,collision)
            a,_=fn(r.np.array([0,64]))
            self.assertEqual(a[1,47],0 if collision else 65535)
            self.assertTrue(r.np.array_equal(p,left))
            self.assertEqual(seen.sum(),2)

    def test_denial(self):
        p=r.np.zeros((64,48),dtype=r.np.uint16)
        own=r.np.zeros_like(p,dtype=r.np.uint8)
        _,record=r.checked(None,None,p,own,r.np.zeros(64))
        self.assertEqual(record["sent"],0)
