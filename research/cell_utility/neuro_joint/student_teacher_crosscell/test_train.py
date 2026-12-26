from io import BytesIO
import unittest

import numpy as np

from . import train as t

u=t.u
cell=t.cell


class Training(unittest.TestCase):
    def test_routes(self):
        a=np.zeros((4,9),np.int64)
        self.assertEqual(u.route(a),([0]*4,0))
        a[2]=[5,1,3,2,3,3,2,1,2]
        self.assertEqual(u.route(a),([0,0,3,0],3))
        self.assertEqual([u.rotate(k) for k in (0,1,2,4,3,7)],[0,2,4,1,6,7])
        self.assertEqual([u.badges(k) for k in u.CONFIG],
                         [[0,0,0],[1,1,1],[2,2,2],[0,1,2],[1,2,0],[2,0,1]])

    def test_wire(self):
        rows=[(i,np.zeros((1,86),np.uint8)) for i in range(24)]
        archive=cell.encode(rows)
        self.assertEqual(archive,cell.encode(cell.decode(archive)))
        pipe=BytesIO()
        n=cell.send(pipe,archive)
        pipe.seek(0)
        self.assertEqual(cell.receive(pipe),(archive,n))

    def test_heldout_zero(self):
        x=np.zeros((1,86),np.uint8)
        x[0,[0,-1]]=1
        weights,calls=u.fit(u.moment([(0,x)]))
        self.assertEqual(calls[0],2)
        self.assertFalse(weights[0].any())
        self.assertEqual(weights[-1,0],round((1<<24)/5))
        self.assertTrue((weights[1:]==weights[-1]).all())

    def test_check_exact(self):
        rng=np.random.default_rng(71)
        x=rng.integers(0,4,size=(11,86),dtype=np.uint8)
        x[:,85]%=2
        gram=u.moment([(0,x)])[0]
        self.assertEqual(u.certified(gram,[0,0]).tolist(),list(u.oracle.solution(gram)[0]))
