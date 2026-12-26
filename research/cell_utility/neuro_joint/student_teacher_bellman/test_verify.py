from unittest import TestCase
from . import verify as v


class Enclosure(TestCase):
    def test_intervals(self):
        self.assertTrue(v.agrees([[1,2],[4,5]],[[2,3],[3,4]]))
        self.assertFalse(v.agrees([[1,2],[4,5]],[[2,3],[6,7]]))

    def test_directions(self):
        records=[]
        for side,cut in ((75,-5),(95,6)):
            states=v.a.np.array([1]*(32+cut)+[v.a.U]*(33-cut),dtype=v.a.np.uint64)
            values=(None,states)
            info=dict(step=side,floor=1,edge=1,terms=5,cut=32,center=16)
            records.append((values,info))
        self.assertEqual(v.bounds(records,944),([6,6],[6,6]))
