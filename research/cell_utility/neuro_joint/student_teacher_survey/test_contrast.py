from fractions import Fraction as Q
from unittest import TestCase
from . import contrast as c


class Identification(TestCase):
    def test_atoms(self):
        table=[[8,1,1,0],[8,0,1,1],[0,1,1,8],[1,1,0,8]]
        atoms,dual,pair,n=c.solve(table)
        a,h,b,i=c.means(atoms,table)
        self.assertEqual(a,h)
        self.assertEqual(b,i)
        self.assertEqual(a-b,Q(4,5))
        self.assertEqual(len(pair),2)
        self.assertTrue(n>0)

    def test_elimination(self):
        v=[(2,0,4),(-1,-3,4),(-1,3,-8)]
        self.assertEqual(set(c.contacts(v,0)),{1,2})
        self.assertEqual(set(c.contacts(v,2)),{0,1})
        self.assertEqual(c.recover(v,0,1)[1],(Q(-1),Q(-1,2)))

    def test_codec(self):
        law=[0,1,Q(1,2),Q(1,7)]+[0]*(2*c.K-3)
        blob=c.encode(law,Q(5,6),Q(1,9),(2,3))
        fixed,a,b=c.decode(blob)
        self.assertEqual(fixed[:4],[0,65535,32768,9362])
        self.assertEqual((a,b),(54613,7282))
        for raw in (blob[:-1],blob+b"0",blob[:267]+b"\xff"+blob[268:]):
            with self.assertRaises(ValueError):
                c.decode(raw)

    def test_pure(self):
        table=[[2,0],[2,0],[0,2],[0,2]]
        test=c.case_values(table,[1,0],1,0)
        self.assertEqual(test["limits"],[0,1])
        for row in test["paths"].values():
            self.assertEqual(Q(row["point"]),int(row["positive"]))
