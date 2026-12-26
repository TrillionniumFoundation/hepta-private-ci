from unittest import TestCase

from . import evaluate as f

np,Q=f.np,f.Q


class Position(TestCase):
    def test_comparison(self):
        gains=np.full((4,48),1,dtype=np.int64)
        records=np.zeros((4,48,4,2),dtype=np.int64)
        records[0,0,2]=[54,1]
        records[3,1,3]=[54,2]
        base=[]
        for j in (2,3):
            starts=records[:,:,j,0]
            scores,_=f.e.evaluate(gains,starts)
            base.append((scores,starts,records[:,:,j,1]))
        mask=np.array([True,False,False,False])
        entry=f.group(gains,records,mask,base,479)
        self.assertEqual(entry["active_rate"],"1/4")
        self.assertEqual(entry["random"],"0")
        self.assertEqual(Q(entry["over_random"]),Q(458,192*f.e.UNIT))
        self.assertEqual(entry["versus_all"]["up"],1)
        self.assertEqual(entry["versus_local"]["up"],1)
