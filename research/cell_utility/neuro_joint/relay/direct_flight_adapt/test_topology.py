from unittest import TestCase
from types import SimpleNamespace
from ..direct_flight_half.test_half import B
from ..direct_flight_hint.history import index
from ..direct_flight_witness.price import Cell,INF
from .topology import MODES,Topology,Adaptive,SITES,received,receiver

EDGES = {0:(0,1),1:(0,3),2:(3,1)}


def graph(mode,profile=0):
    state = Topology(mode,EDGES)
    state.plan(0)
    up = [0]*8
    up[1] = 1<<3
    up[2] = 1<<(6+profile)
    state.update(1,received(1,up))
    for t in range(2,13):
        state.update(t,[0]*8)
    state.plan(1)
    return state


class Calendar(TestCase):
    def test_due(self):
        g = Topology("exact",EDGES)
        g.plan(0)
        self.assertEqual(g.shift[0],(0,False,True))
        with self.assertRaises(ValueError):
            g.plan(1)
        with self.assertRaises(ValueError):
            g.update(2,[0]*8)
        g.update(1,[1,8,64,0,0,0,0,0])
        self.assertEqual(g.shift[0],(0,False,True))

    def test_project(self):
        a,b = graph("exact"),graph("pooled")
        self.assertEqual(a.shift[0],(5,True,True))
        self.assertEqual(a.shift[1],(1,False,True))
        self.assertEqual(b.shift[1],a.shift[0])
        self.assertEqual(graph("exact",1).shift[0],(1,False,True))
        self.assertEqual(graph("pooled",1).shift[0],a.shift[0])
        self.assertEqual(graph("exact_wrong").shift[0],(4,True,False))
        for key in MODES:
            g = graph(key)
            for offset,_,_ in g.shift.values():
                self.assertEqual({receiver(i,offset) for i in SITES},set(SITES))

    def test_role(self):
        topology = Topology("exact",EDGES)
        state = Adaptive(topology,EDGES,255)
        today = [SimpleNamespace(own={},full={},parts=[],index={}) for _ in range(8)]
        root = Cell({v:k for k,v in EDGES.items()})
        topology.plan(0)
        for t in range(1,13):
            state.step(t,[],today,root,[0]*8,[0]*8,False)
            topology.update(t,[0,8,64,0,0,0,0,0])
        topology.plan(1)
        today[1].parts = [(0,0,3,300,35,100)]
        today[7].index = index([B])
        for t in range(13,16):
            orders = [(453,0,120,INF,True)] if t==15 else []
            state.step(t,orders,today,root,[0]*8,[0]*8,False)
        self.assertEqual(state.root.sales,[[453,130]])
        self.assertEqual(state.root.history.modified,1)
