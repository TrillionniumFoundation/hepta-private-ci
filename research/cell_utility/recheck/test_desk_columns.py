import unittest
import numpy as np
from .desk_columns import assign, train, predict, coordinates


class Head(unittest.TestCase):
    def test_frequency(self):
        x = np.eye(3)
        y = np.array([[1,0,0,0,0],[4,0,0,0,0],[0,8,0,0,0]])
        w = train(x,y,"unit")
        np.testing.assert_allclose(w[0][:,0],[2**-.5,2**-.5,0])
        np.testing.assert_array_equal(w[0][:,2:],0)
        np.testing.assert_allclose(predict(x,w),predict(x,train(x,4*y,"unit")))
        self.assertGreater(train(x,y,"freq")[0][1,0],w[0][1,0])

    def test_catalog(self):
        g = np.arange(60).reshape(12,5).tolist()
        scores = np.zeros((60,5))
        self.assertEqual(assign(scores,g).tolist(),list(range(5))*12)
        scores[0,2] = 1
        self.assertEqual(assign(scores,g)[:5].tolist(),[2,0,1,3,4])
        g[1][0] = 0
        with self.assertRaises(ValueError):
            assign(scores,g)

    def test_coordinates(self):
        x = np.random.default_rng(45).normal(size=(120,6))
        projected = coordinates(x@x[:30].T)
        np.testing.assert_allclose(projected@projected.T,1+x@x.T,atol=1e-9)
