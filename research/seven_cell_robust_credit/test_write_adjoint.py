"""Exact checks on small signed signals and equality at the event boundary."""
from fractions import Fraction as F
from itertools import product
import unittest

from event_data import Q
from reactive_credit import Crossings,fast,indexed,naive,prepare,replay
from write_adjoint import sign


class WriteTests(unittest.TestCase):
    def test_suffix_queries(self):
        # Include odd lengths and starts just past the last index.
        for n in range(1,7):
            for row in product((-1,0,1),repeat=n):
                tree=Crossings(row)
                for i in range(n+1):
                    for m in (-1,0,1):
                        for r in (0,1,2):
                            expected=next((j for j in range(i,n) if abs(row[j]-m)>r),n)
                            self.assertEqual(tree.next(i,m,r),expected)

    def test_both_signs_and_all_clocks(self):
        prefix=[Q,-Q,1,-1,0,1]
        weights=[[-3,Q//2,-Q],[5,-Q,2*Q]]
        count=0
        for row in product((-2,0,2),repeat=5):
            x=prefix+list(row)+[7,-1,-3,4]
            truth=[F(v,Q) for v in x]
            for tau in (1,3,7,15):
                task=prepare(x,truth,6,len(x)-4,6,1,tau,weights)
                index=indexed(task)
                self.assertEqual(sorted(index),task.positions)
                for j in task.positions:
                    replay(task,j,index[j])
                    count+=1
                self.assertEqual(fast(task),naive(task))
        # The initial memory is 1. Only -2 can change it until it first fires.
        # After that, two of three continuations produce a write.
        first=3**5-2**5
        later=sum((3**j-2**j)*2*3**(4-j) for j in range(1,5))
        self.assertEqual(count,4*(first+later))

    def test_zero_displacement_and_single_final_write(self):
        x=[Q,-Q,1,1,0,0,0,0,1,0,0,0,0]
        weights=[[0,0,0],[0,0,0]]
        task=prepare(x,[F(v,Q) for v in x],6,9,6,1,1,weights)
        self.assertEqual(indexed(task),{})
        self.assertEqual(fast(task),[])
        task=prepare(x,[F(v,Q) for v in x],6,9,6,0,1,weights)
        self.assertEqual(task.positions,[8])
        score,calls=replay(task,8,indexed(task)[8])
        self.assertEqual((score,calls),(-2*task.metric.unit,-2))

    def test_calendar_changes_sign(self):
        values=[0,1,1,-1,-1,-1,-1]
        def cost(delete,react):
            m=z=total=F(0)
            for i in range(1,3):
                if i==1:
                    change=not delete
                else:
                    change=react and abs(m-values[i])>F(1,2)
                if change:
                    m=F(values[i])
                z=(z+m)/2
                p=values[i]+z-m
                total+=sum((p-values[i+h])**2 for h in (1,4))/4+F(int(change),100)
            return total
        original=cost(False,True)
        self.assertEqual((original,cost(True,False),cost(True,True)),(F(1733,800),3,F(427,200)))
        self.assertEqual([sign(cost(True,x)-original) for x in (False,True)],[1,-1])


if __name__=="__main__":
    unittest.main()
