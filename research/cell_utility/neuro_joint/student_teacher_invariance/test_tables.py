from unittest import TestCase
from . import tables as t


class Frozen(TestCase):
    def test_mantissas(self):
        x=t.np.asarray([[0,1],[t.l.F("0.1"),t.l.F("1e-250")]],dtype=t.l.F)
        data=t.freeze([x,x.T])
        self.assertEqual(len(data),80)
        a,b=t.thaw(data,[(2,2)]*2)
        self.assertTrue(t.np.array_equal(a,x))
        self.assertTrue(t.np.array_equal(b,x.T))

    def test_short_block(self):
        for rows in (48,49,77,96,97):
            local=t.np.ones((rows,96),dtype=t.l.F)
            values=t.np.zeros((rows,7,96),dtype=t.np.int64)
            expected=[]
            for j in range(rows):
                arm=j%8-1
                if arm>=0:
                    values[j,arm]=1
                expected.append(arm)
            self.assertEqual(t.select(local,values).tolist(),expected)
