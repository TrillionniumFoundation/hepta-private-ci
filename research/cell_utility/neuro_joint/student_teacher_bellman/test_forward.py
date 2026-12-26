from unittest import TestCase
from . import forward as a


class Replay(TestCase):
    def test_tiny(self):
        shifts=a.np.array([-1,1],dtype=a.np.int32)
        rows=a.np.array([[a.S]*8+[0]*4,[0]*8+[a.S]*4],dtype=a.np.uint64)
        with a.compiled() as (fn,_):
            for k in range(0,7,2):
                out=fn(6,k,12,1,shifts,rows)
                self.assertEqual(out["forward"],out["backward"])
                self.assertEqual(out["missing"],0)
            usual=fn(2,0,6,0,shifts,rows)
            pair=fn(2,2,6,0,shifts,rows)
            self.assertEqual(usual["forward"]*16,a.S*15)
            self.assertEqual(pair["forward"],a.S)
