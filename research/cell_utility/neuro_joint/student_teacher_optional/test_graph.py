from fractions import Fraction as F
from unittest import TestCase

from . import graph as z,rules


class Access(TestCase):
    def test_unread_and_absent(self):
        visible = z.State(1,0,(False,)*4)
        self.assertEqual(tuple(visible.available(3,"both")),(z.READ,z.QUERY))
        row = visible.advance(z.READ,(0,1,0,1,1,1))
        self.assertEqual(tuple(row.available(1,"both")),(z.QUERY,z.item(0)))
        self.assertEqual(row.advance(z.item(0),1).advance(z.QUERY,1),
                         row.advance(z.QUERY,1).advance(z.item(0),1))
        paid = row.advance(z.item(0),1)
        self.assertEqual(tuple(paid.available(1,"both")),(z.QUERY,))
        with self.assertRaises(ArithmeticError):
            paid.advance(z.item(0),1)

    def test_adaptive_controls(self):
        state = z.State(1,0,(False,)*4)
        seen = state.advance(z.READ,(0,1,0,0,0,0))
        self.assertEqual(rules.choose(seen,3,"both",F(0)),z.QUERY)
        self.assertEqual(rules.choose(seen.advance(z.QUERY,0),3,"both",F(0)),1)
        self.assertEqual(rules.choose(seen.advance(z.QUERY,1),3,"both",F(0)),z.READ)
        mixed = state.advance(z.READ,(0,1,0,1,1,1))
        self.assertEqual(rules.choose(mixed,3,"both",F(0)),z.item(0))
        self.assertEqual(rules.choose(mixed.advance(z.item(0),0),3,"both",F(0)),z.READ)
        self.assertEqual(rules.choose(mixed.advance(z.item(0),1),3,"both",F(0)),1)
        self.assertEqual(rules.choose(mixed,3,"price",F(1)),1)

    def test_one_step(self):
        worlds = z.p.build()
        dag = z.construct(worlds,1)
        for price in (F(0),F(1,100)):
            expected,actions = z.solve(dag,1,"both",price)
            actual,_ = z.replay(worlds,1,"both",price,actions.__getitem__)
            self.assertEqual(expected,actual)
            self.assertEqual(expected.bits,0)
            self.assertEqual(z.verify(dag,1,"both",price,actions)[0],expected.value(price))
            original,_ = z.prior.solve(z.prior.tree(worlds,"base",1),"base")
            self.assertEqual(original.payoff("base",F(0))/z.p.TOTAL,expected.value(price))
