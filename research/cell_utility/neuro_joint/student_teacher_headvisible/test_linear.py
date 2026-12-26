import unittest

from . import linear as q


class Strict(unittest.TestCase):
    def test_dual(self):
        y=(1,)+(0,)*84
        z=(0,)*85
        rows=([0,0],[1,2],[0,0])
        keys=[((0,(x,t)),rows) for x,t in [(y,z),(z,y)]]
        head,report=q.search(keys,"prefix")
        self.assertIsNone(head)
        self.assertEqual(report["state"],"infeasible")
        self.assertEqual(len(report["dual"]),2)

    def test_feasible(self):
        y=(1,)+(0,)*84
        z=(0,)*85
        rows=([0,0],[1,2],[0,0])
        keys=[((0,(z,y)),rows)]
        w,report=q.search(keys,"prefix")
        self.assertEqual(report["state"],"achieved")
        self.assertGreater(w[0],0)
