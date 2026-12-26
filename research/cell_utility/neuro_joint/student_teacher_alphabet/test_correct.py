from fractions import Fraction as Q
from unittest import TestCase

from . import correct as c


class Projection(TestCase):
    def test_projection(self):
        exact=[[1,4],[2,3],[3,2]]
        fine=[[1,2,3,4],[2,5,1,2],[3,2,1,4]]
        coarse=[[a+b,k+d] for a,b,k,d in fine]
        encoded=c.ratios(exact,coarse)
        for i,row in enumerate(exact):
            fixed=[Q(w*row[j//2],5*coarse[i][j//2]) for j,w in enumerate(fine[i])]
            self.assertEqual([sum(fixed[:2]),sum(fixed[2:])],[Q(v,5) for v in row])
            self.assertEqual(sum(abs(x-Q(y,10)) for x,y in zip(fixed,fine[i],strict=True)),
                             sum(abs(Q(x,5)-Q(y,10)) for x,y in zip(row,coarse[i],strict=True)))
            for j in range(2):
                target=Q(exact[i][j],coarse[i][j])/max(Q(e[j],q[j]) for e,q in zip(exact,coarse,strict=True))
                value,d=encoded[j][i]
                self.assertTrue(0<=1-Q(value,1<<d)/target<Q(1,1<<62))
