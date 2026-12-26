from unittest import TestCase
from . import run as m
from .test_probe import blocks

p,w=m.p,m.w


class Compare(TestCase):
    def test_decision(self):
        for side in (1,-1):
            self.assertEqual(m.choose({k:1 for k in p.IDS},side),p.IDS)
        scores={i:i for i in p.IDS}
        self.assertEqual(m.choose(scores,-1)[:6],(2,1,6,5,4,3))
        with self.assertRaises(ArithmeticError):
            m.choose({},-1)

    def test_strict(self):
        self.assertIsNone(m.threshold(-1,1))
        self.assertIsNone(m.threshold(0,2))
        self.assertEqual(m.threshold(2,8),5)
        cost=m.break_even(4,8,2)
        self.assertEqual(cost["retain"],4)
        self.assertIsNone(cost["return_each"])

    def test_direct_aggregate(self):
        fixture=blocks()
        workers={i:w.Owner(i,v) for i,v in fixture.items()}
        truth=[None]*651
        self.assertEqual(m.BASE,((1,0),(218,1),(435,2)))
        for version,src in m.BASE:
            sums=[sum(col) for col in zip(*(k.bases[src] for k in workers.values()),strict=True)]
            truth[version-1]=m.digest(sums)
        choice=m.choose({i:i for i in p.IDS},-1)
        controls={"original":p.IDS,"A":choice,"B":choice}
        paid,ledger,_=m.measure(fixture,workers,controls,truth)
        self.assertEqual(ledger["versions"],9)
        self.assertEqual(ledger["moves"],2*m.t.MOVE)
        self.assertEqual(paid["A"],paid["B"])
        self.assertEqual(ledger["index"]["A"],ledger["index"]["B"])
