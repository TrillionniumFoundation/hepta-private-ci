from unittest import TestCase
from . import verify as v


class Margin(TestCase):
    def test_endpoint(self):
        record=dict(pass_at=6,fail_at=10,level=8,passed=[5,8],failed=[9,12],open_points=3)
        rows=v.bracket(record,8,lambda q:[q-1,q+2])
        self.assertEqual(sorted(rows),[6,7,9,10])
        with self.assertRaises(ValueError):
            v.bracket({**record,"pass_at":5,"passed":[4,7],"open_points":4},8,lambda q:[q-1,q+2])

    def test_absorb(self):
        cols=[[(v.S,[])]]
        self.assertEqual(v.verify_life(cols,0,2,v.v.D)[1],2*v.G)
        with self.assertRaises(ValueError):
            v.verify_gate([],cols,0,[[1,1],[2,2]],0)
