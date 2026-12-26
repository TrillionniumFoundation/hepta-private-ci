from unittest import TestCase

import numpy as np

from . import stream as m


class Stream(TestCase):
    def test_order(self):
        commands=m.requests(list(m.p.IDS)*3)
        self.assertEqual(len(commands),433)
        active=[0]*72
        for _,v,src,k,donor,who,_ in commands[1:]:
            self.assertEqual(active[k],src)
            self.assertEqual(who,k%24+1)
            active[k]=donor
        self.assertFalse(any(active))

    def test_symmetric(self):
        table=np.arange(m.w.SIZE)
        h,b=m.unpack(table)
        ref,z,_=m.t.prior.unpack(list(map(int,table)))
        self.assertTrue(np.array_equal(ref,h))
        self.assertTrue(np.array_equal(z,b))

    def test_reverse(self):
        v=np.zeros((433,m.w.SIZE),dtype="<i2")
        v[1,2]=1
        v[2,2]=-1
        v[-2,2]=1
        v[-1,2]=-1
        m.sequence(v.tobytes())
        v[3,2]=1
        with self.assertRaises(ArithmeticError):
            m.sequence(v.tobytes())
