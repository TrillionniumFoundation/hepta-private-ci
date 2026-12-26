from unittest import TestCase
from . import kernel as a


class Dynamic(TestCase):
    def test_recurrence(self):
        shifts=[-2,1,3]
        rows=[[i+1,15-i,2] for i in range(12)]
        dx,coeff=a.kernel(shifts,rows)
        with a.compiled() as (apply,_):
            for side in a.SIDES:
                state=a.start(12)
                for _ in range(8):
                    result=[]
                    for x in range(len(state)):
                        vals=[0 if x+j<0 else int(state[min(x+j,len(state)-1)]) for j in shifts]
                        totals=[sum(z*w for z,w in zip(vals,row,strict=True)) for row in coeff.T.tolist()]
                        left,right=max(totals[:8]),max(totals[8:])
                        bound=max((100-side)*left+side*right,100*(left if side==75 else right))
                        result.append(bound//(a.S*100))
                    apply(side,dx,coeff,state)
                    self.assertEqual(result,state.tolist())

    def test_sources(self):
        for size,threshold in zip(a.SIZES,(189,467,749),strict=True):
            labels,cut=a.source(size)
            self.assertEqual(len(labels),64)
            self.assertEqual(threshold,cut)

    def test_monotone(self):
        state=a.start(32)
        for side in a.SIDES:
            info=dict(radius=32,center=8,terms=3,edge=1,side=side)
            self.assertEqual(a.limits(state,info,1000),(-1,-1))
