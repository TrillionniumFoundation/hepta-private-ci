from itertools import combinations,combinations_with_replacement,product
from math import prod
from unittest import TestCase

from . import basis as b


class Basis(TestCase):
    def test_greedy_minimum(self):
        atoms = ((0,6,5,5),(1,5,3,4),(2,4,3,3),(1,5,5,4))
        codec = b.Codec.make(atoms)
        # Independent 2 by 2 minors over the centered differences.
        columns = [tuple(b.diff(row,k)-b.diff(atoms[0],k) for row in atoms[1:])
                   for k in combinations(range(5),2)]
        costs = []
        for x,y in combinations(columns,2):
            if any(x[j]*y[k]!=x[k]*y[j] for j,k in combinations(range(3),2)):
                costs.append(prod(1+13*(max(0,*col)-min(0,*col)) for col in (x,y)))
        self.assertEqual(len(codec.fields),2)
        self.assertEqual(min(costs),prod(1+13*d for d in codec.spans()))
        for n in range(1,7):
            for case in combinations_with_replacement(atoms,n):
                row = b.n.reference(case)
                self.assertEqual(codec.restore(codec.encode(row,n),n),row)

    def test_constant(self):
        codec = b.Codec.make([(7,42)])
        self.assertEqual(codec.encode((21,126),3),b"")
        self.assertEqual(codec.restore(b"",71),(497,2982))
        self.assertEqual(codec.bytes(128)["basis"],0)
        self.assertRaises(ArithmeticError,codec.encode,(21,127),3)

    def test_range_and_roundtrip(self):
        codec = b.Codec.make([(0,4,8),(1,2,7),(2,0,6)])
        self.assertEqual(codec.bytes(1)["basis"],1)
        self.assertRaises(ArithmeticError,codec.restore,b"",1)
        self.assertRaises(ArithmeticError,codec.restore,b"\xff",1)
        self.assertRaises(ArithmeticError,codec.encode,(1,1,7),1)
        self.assertRaises(ArithmeticError,codec.restore,b"",0)
        for k in (0,1,2,3,16):
            self.assertEqual(b.size(256**k),k)
            self.assertEqual(b.size(256**k+1),k+1)

    def test_cube_rank(self):
        atoms = tuple(product((1,2),repeat=5))
        codec = b.Codec.make(atoms)
        self.assertEqual(codec.spans(),(1,)*5)
        self.assertEqual(codec.atoms,32)
        self.assertEqual(codec.bytes(9)["basis"],3)
