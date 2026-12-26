from types import SimpleNamespace
from unittest import TestCase
from ..direct_flight_half.test_half import EDGES,B
from ..direct_flight_hint.history import index
from ..direct_flight_witness.price import Cell,INF
from .retire import Timed,RULES,price,progress


def watch(due):
    root = Cell({(0,1):0})
    models = {("matched",rule):Timed(EDGES,"matched",rule) for rule in RULES}
    slots = list(range(384))
    j = (due-1)*32+4
    slots[j],slots[0] = slots[0],slots[j]
    for t in range(1,13):
        books = [SimpleNamespace(own={},full={},parts=[],index={}) for _ in range(8)]
        books[1].parts = [(0,0,3,300,35,100)]
        books[2].index = index([B])
        current = slots[(t-1)*32:t*32]
        groups = [set(current[4*i:4*i+4]) for i in range(8)]
        upcoming = set(slots[t*32:t*32+32])
        orders = [(93,0,97,INF,True)] if t==due==3 else []
        progress(models,t,groups,upcoming,(orders,books,root,[0]*8,[0]*8,False))
    return [models["matched",rule] for rule in RULES]


class TestClock(TestCase):
    def test_early(self):
        films = watch(3)
        for item in films:
            self.assertEqual(item.root.sales,[[93,6]])
            self.assertEqual(item.root.history.traffic[0][1],1)

    def test_delay(self):
        films = watch(2)
        self.assertEqual([i.root.history.traffic[0][1] for i in films],[1,1,1,0])
        self.assertEqual(films[3].root.stats["omitted"],1)
        self.assertEqual([i.sent for i in films],[1,1,1,1])

    def test_own(self):
        self.assertEqual([i.sent for i in watch(1)],[1,0,0,0])
        m = Timed(EDGES,"local","shared")
        with self.assertRaises(ValueError):
            m.observe(1,[set(range(4))]*8,None)
        with self.assertRaises(ValueError):
            m.observe(1,[set(range(4*i,4*i+4)) for i in range(8)],set())

    def test_size(self):
        p = price()
        self.assertLessEqual(p["joint_bytes"],p["deployment_bytes"])
        self.assertLess(p["deployment_bytes"],p["direct_nibbles"])
