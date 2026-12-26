from fractions import Fraction
from random import Random
from unittest import TestCase

from .catalog import at,choose,groups,masses,results,uniform,zeta


class CatalogTests(TestCase):
    def test_exhaustive(self):
        rng = Random(137)
        for k in range(1,8):
            records = []
            for i in range(45):
                n = rng.randrange(0,6)
                preds = [(rng.choice([0,1<<rng.randrange(k)]),rng.randrange(2)) for _ in range(n)]
                records.append((i%7,rng.randrange(1<<k),n,preds))
            hist,d = masses(records)
            table = zeta(hist,k)
            for subset in range(1<<k):
                approved = [r for r in records if not r[1]&~subset]
                expected = [Fraction(len(approved),len(records)),0,0,0]
                for t in range(7):
                    total = sum(r[2] for r in records if r[0]==t)
                    self.assertGreater(total,0)
                    for task,_,n,predictions in approved:
                        if task==t:
                            expected[1] += Fraction(n,7*total)
                            for label,correct in predictions:
                                if not label&~subset:
                                    expected[2] += Fraction(1,7*total)
                                    expected[3] += Fraction(correct,7*total)
                self.assertEqual(expected,[Fraction(r[subset],v) for r,v in zip(table,d,strict=True)])
            for b,bag in enumerate(groups(k)):
                self.assertEqual(uniform(hist,b,k),[sum(r[s] for s in bag) for r in table])
            choices = choose(hist,table,k)
            result = results(hist,table,d,choices,k)
            self.assertEqual(result[k]["policies"]["uniform"],at(table,d,(1<<k)-1))

    def test_siblings_and_rank(self):
        # All rows share one task. A occurs 6 times, always with C or D.
        # B occurs alone 5 times. At cap one, A gives zero usable rows.
        masks = [5]*3+[9]*3+[2]*5
        hist,d = masses([(0,m,1,[(0,1)]) for m in masks])
        table = zeta(hist,4)
        selection = choose(hist,table,4)
        self.assertEqual(selection[1]["chosen"],2)
        self.assertEqual(selection[1]["frequent"],1)
        self.assertEqual(table[1][1],0)
        self.assertGreater(table[1][2],0)
        self.assertGreater(table[1][5]-table[1][4],table[1][1]-table[1][0])
        self.assertTrue(results(hist,table,d,selection,4)[1]["strict"])

    def test_predicted_name(self):
        records = [(0,1,3,[(2,1),(1,0),(0,1)])]
        hist,d = masses(records)
        table = zeta(hist,2)
        self.assertEqual(at(table,d,1)["rows"],1)
        self.assertEqual(at(table,d,1)["represented"],2/3)
        self.assertEqual(at(table,d,1)["charged"],2/3)
        self.assertEqual(at(table,d,3)["charged"],1/3)

    def test_integer_tie(self):
        records = [(0,1,11,[]),(1,2,13,[]),(2,4,19,[])]
        hist,d = masses(records)
        table = zeta(hist,3)
        self.assertEqual(d[1],11*13*19*3)
        self.assertEqual(choose(hist,table,3)[2]["chosen"],3)
        self.assertEqual(choose(hist,table,3)[2]["frequent"],3)
        with self.assertRaises(ValueError):
            zeta({16:[0]*4},4)
        with self.assertRaises(ValueError):
            zeta(hist,16)
