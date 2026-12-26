from fractions import Fraction as F
from itertools import permutations,product
from unittest import TestCase

from . import optimum as o


class TestTree(TestCase):
    def test_minimax(self):
        for n in range(2,8):
            batch=[(i,1+(i*i+5*k+3*i*k)%17) for k in (0,1) for i in range(1,n+1)]
            front,stats=o.scan(batch)
            original=tuple(range(1,n+1))
            unique={tuple(o.b.profile(order)[i] for i in original):order for order in permutations(original)}
            for radius in (F(0),F(1,16),F(1,5),F(3,8),F(1)):
                for repeats,fee in ((1,0),(2,7)):
                    got,_=o.choose(batch,front,radius,repeats,fee)
                    best=min([F(0)]+[o.direct(o.values(batch,order),radius)*repeats+fee
                                     for order in unique.values()])
                    self.assertEqual(got,best)
                    self.assertEqual(got<0,radius<o.crossing(front,repeats,fee))

    def test_lattice(self):
        values=[-9,-1,3]
        for count in (3,6,9):
            for rho in (F(1,8),F(1,4),F(3,5),F(1)):
                masses=(v for v in product(range(count+1),repeat=3) if sum(v)==count and
                        sum(abs(k-count//3) for k in v)<=2*count*rho)
                best=max(sum(x*y for x,y in zip(values,v)) for v in masses)
                result=o.direct(values,o.discrete(rho,count))*count/3
                self.assertEqual(best,result)

    def test_dual(self):
        with self.assertRaises(ArithmeticError):
            o.prove([[1,0],[0,1]],[[True,True]]*2,[0,1],(1,1))
        self.assertEqual(o.prove([[1,0],[0,1]],[[True,True]]*2,[1,0],(1,1)),0)
