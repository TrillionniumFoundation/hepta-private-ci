from unittest import TestCase
from random import Random
from .ledger import (Q,Context,table_values,search,brute_force,decode,distribute,
                     FACTOR,BYTE,UNIT,terms)


class Test(TestCase):
    def test_independent_search(self):
        rng = Random(772)
        for n in range(1,6):
            cases = [(rng.randrange(1,50)*FACTOR,
                      [[rng.randrange(13) for _ in range(4)] for j in range(n)]) for i in range(4)]
            r = search([a for a,m in cases],[table_values(m) for a,m in cases])
            self.assertEqual((r["optimum"],r["table"],r["tied"],r["strict"]),brute_force(cases,n))

    def test_visibility(self):
        z = (Q,0,0)
        u = (Q//2,Q//2,0)
        a = Context()
        for step in range(10):
            obs = a.observe((u,u,z,u))
            self.assertEqual(obs["none"],4*int(step>=8)+2)
            self.assertEqual(obs["initial"],obs["none"])
            self.assertEqual(obs["earlier"],obs["none"]+int(step>0))
            self.assertEqual(obs["rotated"],obs["none"])
            with self.assertRaises(ValueError):
                a.observe((u,u,z,u))
            a.settle("refer","decline")
        with self.assertRaises(ValueError):
            a.settle("decline","refer")

    def test_prices(self):
        self.assertEqual(100000*BYTE,UNIT)
        row = dict(points=[10,12,5,0],standalone=[368,644,1012,1288],panels=1,joint=1472)
        self.assertEqual(terms(row,"free"),0)
        self.assertEqual(terms(row,"matched"),0)
        self.assertEqual(terms(row,"installed"),10*FACTOR-(1472-368)*BYTE)
        self.assertEqual(terms(row,"installed")-terms(row,"carry"),14*BYTE)

    def test_route(self):
        for word in (0,1,255,6,677,65535):
            self.assertEqual(distribute(word),14)
            self.assertEqual(sum(x<<(2*i) for i,x in enumerate(decode(word))),word)
        with self.assertRaises(ValueError):
            decode(65536)
