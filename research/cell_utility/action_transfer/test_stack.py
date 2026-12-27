from unittest import TestCase
import numpy as np
from .stack import history,basis,packets,cross,equation,readout,soft
from .lexical import layout


class Stack(TestCase):
    def test_state(self):
        y = np.array([1,0,0,0,0,1,0,0])
        h = history(np.array([6,2]),y,2)
        np.testing.assert_equal(h,[[2,3],[1,0],[1,1],[1,2],[1,3],[1,3],[2,3],[2,3]])

    def test_cross_source(self):
        y = np.array([1,0,1,0,1,0],np.int32)
        n = np.array([2,2,2])
        data = dict(indices=np.array([1,2,3,1,2,4]),ptr=np.arange(7),
                    y=y,sizes=n,shard=np.arange(3))
        z = layout(data,2,True)
        h = history(n,y,2)
        msg,_ = packets(z,h,2,range(3))
        p = sum(msg.values())-msg[0]
        self.assertTrue(np.array_equal(p,msg[1]+msg[2]))
        a = basis(p,z[1],2)
        y[:2] = [0,1]
        z = layout(data,2,True)
        other,_ = packets(z,history(n,y,2),2,range(3))
        b = basis(sum(other.values())-other[0],z[1],2)
        self.assertFalse(np.array_equal(msg[0],other[0]))
        for u,v in zip((*a[0],a[1]),(*b[0],b[1]),strict=True):
            np.testing.assert_equal(u,v)
        eq,_,_ = cross(z,history(n,y,2),2,other,"main")
        self.assertTrue(np.isfinite(readout(list(eq.values()))).all())

    def test_ridge(self):
        x = np.array([[1.,2.,1.],[0.,1.,1.],[3.,0.,1.]])
        y = np.array([0,1,1])
        e = equation(x,y,2)
        self.assertEqual(e[2],(6+6)*8)
        w = readout([e])
        expected = np.linalg.solve(x.T@x+np.diag([8,8,0]),x.T@np.eye(2)[y])
        np.testing.assert_allclose(w,expected)
        np.testing.assert_allclose(soft(x+1000),soft(x))
