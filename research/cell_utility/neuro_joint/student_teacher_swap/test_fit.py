"""Compare the leave-one-out tree against cold exact bases and check strict improvement."""
from random import Random
from unittest import TestCase

from . import fit as f


class TestTransfer(TestCase):
    def test_decision(self):
        self.assertEqual(f.schedule((7,2),[(6,3),(7,2)]),{"source":None,"target":None})
        self.assertEqual(f.schedule((7,2),[(8,2),(7,1),(8,1)]),{"source":0,"target":1})

    def test_tree(self):
        rng=Random(2403)
        for n in (1,2,3,5,12):
            for _ in range(4):
                def row():
                    return tuple(rng.randint(-1,1) for _ in range(9))
                matrix={i:[[row() for _ in range(rng.randrange(1,4))] for j in range(n)] for i in range(3)}
                target=[row(),row(),row()]
                base,out,offers=f.sequence(matrix,target)
                def direct(groups):
                    raw=[v for group in groups for v in group]
                    rank=len(f.b.Basis(raw).rows)
                    return rank,len(f.b.Basis(raw+target).rows)-rank
                for i,col in matrix.items():
                    self.assertEqual(base[i],direct(col))
                    for k in range(n):
                        left=col[:k]+col[k+1:]
                        self.assertEqual(out[i][k],direct(left))
                        for j,donor in matrix.items():
                            if i!=j:
                                self.assertEqual(offers[i,j][k],direct(left+[donor[k]]))
