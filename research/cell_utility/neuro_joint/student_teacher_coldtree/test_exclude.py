from fractions import Fraction as F
from itertools import combinations,permutations
from unittest import TestCase

from . import exclude as e


class TestExclusion(TestCase):
    def test_relaxation(self):
        leaves={i:(i*21)%103 for i in range(7)}
        groups={tri:193+sum(tri)**2 for tri in combinations(leaves,3)}
        bound,proof=e.pack_floor(leaves,groups,2)
        exact=min(groups[x]+groups[y]+leaves[z] for x in groups for y in groups for z in leaves
                  if len(set(x+y+(z,)))==7)
        self.assertLessEqual(bound,exact)
        self.assertEqual(proof["inequalities"],42)

    def test_positive(self):
        batch=[(i,(i*i+j*51)%37+2) for i in range(1,7) for j in (0,1,2)]
        lines,_=e.lines(batch)
        choices={tuple(e.r.b.profile(order)[i] for i in range(1,7)):order
                 for order in permutations(range(1,7))}
        for rho in (F(0),F(1,11),F(1,4),F(5,6),F(1)):
            lower=min(a+b*rho for a,b,*_ in lines)
            for depths,order in choices.items():
                if depths!=e.o.levels(6):
                    self.assertLessEqual(lower,e.o.direct(e.o.values(batch,order),rho))
