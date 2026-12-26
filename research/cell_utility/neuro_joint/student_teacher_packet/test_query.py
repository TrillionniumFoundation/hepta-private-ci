from math import factorial,prod
from unittest import TestCase

from . import query as q

np=q.np


class Coefficients(TestCase):
    def test_uniform(self):
        rows=np.full((96,4),q.l.SIZE//4,dtype=np.uint64)
        counts=[(47,0,0,0),(0,0,0,47),(12,11,12,12),(4,20,21,2),(12,11,12,12)]
        keys=np.array([q.l.rank(row) for row in counts],dtype=np.uint16)
        with q.compiled() as (lib,cc):
            with q.prepare(lib,rows) as (ptr,memory):
                high,shifts,report=q.coefficients(lib,ptr,keys)
                self.assertFalse(report["all_columns_checked"])
                for j,row in enumerate(counts):
                    path=factorial(47)//prod(factorial(k) for k in row)
                    value=path*3*(576*q.l.SIZE//4)**47
                    shift=max(0,value.bit_length()-64)
                    self.assertTrue((shifts[j]==shift).all())
                    self.assertTrue((high[j]==value>>shift).all())
                self.assertRaises(ArithmeticError,q.coefficients,lib,ptr,np.array([19600],dtype=np.uint16))
            rows[4,0]-=1
            with self.assertRaises(ArithmeticError):
                with q.prepare(lib,rows):
                    self.fail("invalid measure admitted")
