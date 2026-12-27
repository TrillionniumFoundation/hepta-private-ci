import unittest
import numpy as np
from .lexical import compact,restore,local,layout,fit


class Lex(unittest.TestCase):
    def test_frame(self):
        a = np.array([831,0,12,0,0,4],dtype=np.int64)
        msg = compact(a)
        np.testing.assert_array_equal(restore(msg,len(a)),a)
        for b in (msg[:-1],msg+bytes(8),msg[:8]+msg[8:16]+msg[8:16]+msg[-8:],msg[:-4]+bytes(4)):
            self.assertRaises(ValueError,restore,b,len(a))
        self.assertRaises(ValueError,restore,msg,len(a)+1)

    def test_collision_and_boundaries(self):
        data = dict(indices=np.array([1,257,513,1,16384,32768]),ptr=np.array([0,3,4,6]),
                    shard=np.array([0,1]),sizes=np.array([2,1]),y=np.array([0,1,1],np.int32))
        z = layout(data,2,True)
        self.assertEqual(z[0].nnz,4)
        np.testing.assert_equal(z[3],[2,0,2])
        a = local(z,z[-1]==0,2)
        b = local(z,z[-1]==1,2)
        c = local(z,z[-1]>=0,2)
        np.testing.assert_array_equal(a+b,c)
        self.assertEqual(c[2:4].tolist(),[1,1])
        self.assertRaises(ValueError,fit,b,z[1],2)
        g,logp,_,_ = fit(c,z[1],2)
        self.assertTrue(np.all(np.isfinite(g)))
        np.testing.assert_allclose(np.exp(logp).sum(axis=2),1.)
