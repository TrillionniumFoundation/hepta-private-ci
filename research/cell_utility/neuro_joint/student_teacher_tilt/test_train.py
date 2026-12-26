from unittest import TestCase
from unittest.mock import patch
from fractions import Fraction as Q

from . import evaluate as v

f,h,np = v.f,v.h,v.np


class Fresh(TestCase):
    def test_indices(self):
        old = f.g.seed()[0]
        for number in (0,old,(1<<256)-1):
            rows = {f.position(number,j) for j in range(f.PANEL_COUNT)}
            self.assertEqual(len(rows),6144)
            self.assertTrue(all(seed>old and 0<=j<f.BLOCK for seed,j in rows))
            self.assertRaises(ArithmeticError,f.position,number,-1)
            self.assertRaises(ArithmeticError,f.position,number,f.PANEL_COUNT)
        self.assertRaises(ArithmeticError,f.position,1<<256,0)

    def test_aggregate(self):
        people = np.repeat(np.array([[0,8,32],[7,9,95],[7,20,38]],dtype=np.int32),16,axis=1)
        data = np.zeros((3,48,f.r.WIDTH),dtype=np.uint16)
        data[0,2,0] = 91
        data[0,3,1] = 111
        data[1,45,0] = 87
        data[2,39,1] = 500
        with patch.object(h,"load",return_value=(Q(1),Q(1,40000),458)):
            row = h.analyze(people,data)
            ledger = v.ledger(people,data)
            v.verify(row,ledger)
            ledger[0][1] -= 1
            self.assertRaises(ArithmeticError,v.verify,row,ledger)
            data[0,3,1] = 53
            self.assertRaises(ArithmeticError,h.analyze,people,data)
