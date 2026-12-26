from types import SimpleNamespace
from unittest import TestCase
from ..direct_flight_half.test_half import EDGES,B
from ..direct_flight_hint.history import index
from ..direct_flight_witness.price import Cell,INF
from .window import Phase,clock_price


class Tool:
    def __init__(self,ok=True):
        self.log = []
        self.ok = ok

    def selected(self,q,arm):
        self.log.append((q,arm))
        return SimpleNamespace(price=95 if self.ok else 100,scans=7)


def episode(name,phase,duplicate=False,ok=True):
    s = Phase(EDGES,name)
    root = Cell({(0,1):0})
    source = Tool(ok)
    order = list(range(384))
    j = 64+8*phase+5
    order[0],order[j] = order[j],0
    if duplicate:
        order[1],order[77] = order[77],1
    slots = {k:divmod(n//8,4) for n,k in enumerate(order)}
    for t in range(1,13):
        keys = order[32*(t-1):32*t]
        consumed = [set(keys[i::8]) for i in range(8)]
        books = [SimpleNamespace(own={},full={},index={},parts=[]) for _ in range(8)]
        books[1].parts = [(0,0,3,300,35,100)]
        books[2].index = index([B])
        pending = []
        if t==3:
            pending.append((j,0,SimpleNamespace(primary=97,q=10),INF))
        if duplicate:
            books[1].full[1] = 95
            if t==3:
                pending.append((77,1,SimpleNamespace(primary=97,q=11),INF))
        s.publish(t,slots,consumed,pending,books,root,[0]*8,[0]*8,False,source)
    return s,source.log


class Position(TestCase):
    def test_all(self):
        for position in range(4):
            for code in range(4):
                agent,calls = episode("matched"+str(code),position)
                self.assertEqual(calls,[(10,1)] if position==code else [])
                self.assertEqual(agent.sent,int(position==code))
                self.assertEqual(agent.skipped,int(position!=code))

    def test_right(self):
        agent,calls = episode("matched0",0,True)
        self.assertEqual(calls,[(10,1)])
        self.assertEqual(agent.conflicts,1)
        self.assertEqual(agent.scans,7)
        other,calls = episode("matched2",0,True)
        self.assertEqual(calls,[(11,1)])
        self.assertEqual(other.conflicts,0)
        with self.assertRaises(ValueError):
            episode("matched",0,False,False)

    def test_clock(self):
        k = clock_price()
        self.assertLessEqual(k["joint"],144*k["per_window"])
        self.assertLessEqual(k["per_window"],64)
