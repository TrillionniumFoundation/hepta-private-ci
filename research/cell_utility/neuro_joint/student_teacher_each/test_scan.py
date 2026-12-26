from unittest import TestCase
from . import scan as s


class Small(TestCase):
    def test_one(self):
        z=s.np.array([-1,2],s.np.int32)
        w=s.np.asarray([[s.S]*8+[0]*4,[0]*8+[s.S]*4],s.np.uint64)
        with s.compiled() as (advance,_):
            for side in (75,95):
                row=s.np.asarray([0]*3+[s.S]*4,s.np.uint64)
                advance(side,(z,w),row)
                target=s.S*3//4 if side==75 else s.S
                self.assertEqual(row.tolist(),[0]+[target]*3+[s.S]*3)

    def test_two(self):
        z=s.np.array([-1,1],s.np.int32)
        w=s.np.asarray([[s.S]*8+[0]*4,[0]*8+[s.S]*4],s.np.uint64)
        with s.compiled() as (advance,_):
            for side in (75,95):
                row=s.np.asarray([0]*4+[s.S]*5,s.np.uint64)
                advance(side,(z,w),row,True)
                target=s.S*(2*side-100)//100
                self.assertEqual(row.tolist(),[0]*2+[target]*2+[s.S]*5)
