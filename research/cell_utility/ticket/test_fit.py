from unittest import TestCase
import numpy as np
from .fit import analytic,bias,bp,digest,errors,hidden,infer,merge,removal,ridge,stats,D,K


class Learning(TestCase):
    def test_reverse(self):
        r=np.random.default_rng(100)
        x,y,b,w=[r.normal(size=s) for s in [(7,3),(7,4),(3,5),(6,4)]]
        loss,db,dw=errors(x,y,b,w)
        self.assertGreater(loss,0)
        for array,grad in ((b,db),(w,dw)):
            for idx in np.ndindex(array.shape):
                old=array[idx]
                array[idx]=old+1e-5
                plus=errors(x,y,b,w)[0]
                array[idx]=old-1e-5
                minus=errors(x,y,b,w)[0]
                array[idx]=old
                self.assertAlmostEqual((plus-minus)/2e-5,grad[idx],places=7)

    def test_remove(self):
        r=np.random.default_rng(71)
        blocks=[(bias(r.integers(-2,3,size=(91,D-1))),r.integers(0,K,91)) for _ in range(4)]
        a,b=removal(blocks)
        self.assertEqual(digest(a),digest(b))
        orig=analytic(blocks,"direct",41)
        self.assertNotEqual(digest(a),digest(orig))
        x=np.vstack([u for u,y in blocks])
        y=np.concatenate([z for u,z in blocks])
        self.assertEqual(infer(a,x).tolist(),infer(b,x).tolist())
        f=hidden(x,orig[0])
        self.assertTrue(np.array_equal(4096*f,np.rint(4096*f)))
        self.assertTrue(np.array_equal(stats(f,y)[0],merge(stats(hidden(u,orig[0]),z) for u,z in blocks)[0]))
        self.assertTrue(np.allclose(np.linalg.solve(f.T@f+np.diag([64]*48+[0]),
                                                   f.T@np.eye(K)[y]),orig[1]))
        trained=bp(blocks,41)
        self.assertEqual(infer(trained,x).shape,(len(x),))

    def test_bias(self):
        w=ridge(np.diag([2.,4.]),np.array([[1.],[2.]]))
        self.assertAlmostEqual(w[1,0],.5)
        self.assertAlmostEqual(w[0,0],1/66)
