from math import factorial,prod
from unittest import TestCase

from . import law as a


class WholePanel(TestCase):
    def test_counts(self):
        for n in (1,3,16,47,48):
            rows=a.states(n)
            self.assertEqual([a.l.rank(row) for row in rows],list(range(len(rows))))
        self.assertLess(a.EPS,1e-11)
        self.assertLessEqual(a.TOTAL.bit_length(),a.WIDTH*8)

    def test_uniform(self):
        table=[[a.Q48//4]*4]*288
        with a.compiled() as (kernel,cc):
            rows=a.unpack(a.produce(kernel,table))
            self.assertEqual(a.verify(rows,table),16)
            for j,key in enumerate(a.states(48)):
                ways=factorial(48)//prod(factorial(n) for n in key)
                expected=ways*(a.D*a.Q48//4)**48
                self.assertTrue(all(v[j]==expected for v in rows))
            table[0]=[0]*4
            self.assertRaises(ArithmeticError,a.produce,kernel,table)
            zeros=a.np.zeros((288,4),dtype=a.np.uint64)
            out=a.np.zeros((4,a.N,a.WIDTH),dtype=a.np.uint8)
            self.assertNotEqual(kernel(zeros,zeros.size,out,out.size),0)
            self.assertNotEqual(kernel(zeros,zeros.size,out,out.size-1),0)
