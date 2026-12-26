from itertools import permutations
from types import SimpleNamespace
from unittest import TestCase
from ..direct_flight_half.test_half import EDGES,B
from ..direct_flight_hint.history import index
from ..direct_flight_witness.price import Cell,INF
from .address import announce,recover,accepted,rank,restore,acquire
from .end import methods,progress


class Orders(TestCase):
    def test_permutations(self):
        for n,p in enumerate(permutations(range(8))):
            self.assertEqual(rank(p),n)
            self.assertEqual(restore(n),p)
        with self.assertRaises(ValueError):
            restore(40320)

    def test_expiration(self):
        rows,tariff = acquire(3)
        self.assertEqual(tariff["index"],[2,2])
        self.assertEqual(tariff["daily"],[1176,24])
        self.assertEqual(tariff["expired"],[1176,24])
        packet = announce(0,rows[0])
        self.assertEqual(recover(1,packet),(None,b"\xff"))
        self.assertFalse(accepted(0,b"\x01"))
        for bad in (packet[1:],packet+b"\x00",packet[:1]+b"\xff\xff"+packet[3:]):
            with self.assertRaises(ValueError):
                recover(0,bad)


def market(tie):
    cases = methods(EDGES,False)
    root = Cell({(0,1):0})
    schedule = list(range(384))
    schedule[0],schedule[64] = schedule[64],0
    for t in range(1,13):
        books = [SimpleNamespace(own={},full={},parts=[],index={}) for i in range(8)]
        if tie:
            books[4].full = {0:95}
            if t>=2:
                books[1].full = {0:95}
        else:
            books[1].parts = [(0,0,3,300,35,100)]
            books[2].index = index([B])
        orders = [(93,0,97,INF,True)] if t==3 else []
        keys = schedule[32*(t-1):32*t]
        seen = [set(keys[4*i:4*i+4]) for i in range(8)]
        upcoming = set(schedule[32*t:32*(t+1)])
        sinks = dict.fromkeys(upcoming,5)
        progress(cases,t,seen,upcoming,sinks,(orders,books,root,[0]*8,[0]*8,True))
    return cases


class Bids(TestCase):
    def test_match(self):
        cases = market(False)
        for rule in ("deadline","broadcast","buyer","expired"):
            self.assertEqual(cases["matched",rule].root.sales,[[93,6]])
        self.assertEqual(cases["matched","wrong"].info["missed"],1)
        self.assertEqual(cases["matched","wrong"].root.sales,[])

    def test_tie(self):
        cases = market(True)
        self.assertEqual(cases["gate","deadline"].root.sales,[[93,16]])
        self.assertEqual(cases["gate","broadcast"].root.sales,[[93,2]])
        self.assertEqual(cases["gate","buyer"].root.sales,[[93,2]])
        self.assertEqual(cases["gate","wrong"].root.sales,[])
