from unittest import TestCase

from . import fit as f


class Candidate(TestCase):
    def test_order(self):
        ids=f.order([1]*4,[20,20,100,50],[1,1,5,1],[1,10,5,50])
        self.assertEqual(ids,[0,2,1,3])
        self.assertEqual(f.prefix(ids,[1,1,5,1],[1,10,5,50],12,1),(2,6,6))
        self.assertEqual(f.prefix(ids,[1,1,5,1],[1,10,5,50],2,3),(0,0,0))

    def test_promotion(self):
        initial=[-1,-2,2,1]
        result=f.replace(initial,[2,0,3,1],2,1)
        self.assertEqual(result,[2,-2,2,1])
        self.assertEqual(initial,[-1,-2,2,1])

    def test_choice(self):
        def row(z,active,score,edits,ok):
            return dict(power=z,score=dict(laws=dict(one=dict(active=[active,active+1])),
                                           resource=[score,score+1]),modified=edits,passed=dict(risk=ok))
        rejected=row(1,100,20,0,False)
        self.assertIsNone(f.best([rejected]))
        entries=[row(1,1,2,3,True),row(2,2,1,9,True),row(3,2,2,8,True),row(4,2,2,3,True),
                 row(5,2,2,3,True),rejected]
        self.assertEqual(f.best(entries)["power"],5)
