import unittest
from . import audit as a


class Independent(unittest.TestCase):
    def test_envelope(self):
        x={0:([1,1],[0,2],[1,0])}
        a.check_envelope(x,[["0","2/3",2,-2],["2/3","1",0,1]])
        self.assertRaises(ArithmeticError,a.check_envelope,x,[["0","1",2,-1]])

    def test_strict(self):
        x=(1,)+(0,)*84
        y=(0,)*85
        records=([0,0],[0,1],[0,0])
        keys=[((0,(x,y)),records),((0,(y,x)),records)]
        answer=a.unachievable(keys,{"dual":[[1,0,1,0],[1,1,1,0]]})
        self.assertEqual(answer["required"],2)
        self.assertRaises(ArithmeticError,a.unachievable,keys,{"dual":[[1,0,1,0]]})
