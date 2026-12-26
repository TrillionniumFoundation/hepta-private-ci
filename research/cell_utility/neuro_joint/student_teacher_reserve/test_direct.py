from unittest import TestCase
from . import direct as d


class Fixed(TestCase):
    def test_support(self):
        k=d.K
        # Every nonzero magnitude stops. Zero repeats until deadline.
        policy=bytes([0])*k+bytes([1])+bytes([2])*k
        policy=policy*16+bytes([0])*(k+1)+bytes([2])*k
        values=[-100,0,1070,-1070]
        totals=[]
        for j in values:
            bins=[0]*(4*k+1)
            bins[2*k+j]=d.m.T
            totals.append(bins)
        summary=d.tensors(totals)
        with d.compiled() as (fn,_):
            for i,value in enumerate(values):
                row,lost=d.check_one(fn,policy,summary,[i]*7)
                self.assertEqual(lost,0)
                self.assertEqual(row,[d.U*int(j>=value) for j in range(-3*k,k+1)])
            row,lost=d.check_one(fn,policy,summary,[1]*6+[3])
            self.assertEqual(row[k],d.U)
            self.assertEqual(lost,0)
