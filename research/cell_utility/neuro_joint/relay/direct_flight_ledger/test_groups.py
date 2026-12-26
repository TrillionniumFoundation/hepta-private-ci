from types import SimpleNamespace
from unittest import TestCase
from .groups import Ledger,HAS,ALL,prices,cheaper,split
from ..direct_flight_half.test_half import B,EDGES
from ..direct_flight_hint.history import index
from ..direct_flight_witness.price import Cell,INF
from ..direct_flight_monotone.match import Stable


def frame():
    return [SimpleNamespace(own={},full={},parts=[],index={}) for _ in range(8)]


def example(together):
    # Hold the free common support fixed. Each price belongs to a different slot.
    ledger = Ledger(EDGES,"local",[])
    histories = [Stable("local",EDGES,m) for m in range(256)]
    root = Cell({(0,1):0})
    for t in range(1,145):
        books = frame()
        for i in (1,2,3):
            if (together or t>=i) and t<12:
                books[i].full[i-1] = 130
        args = t,[],books,root,[0]*8,[0]*8,False
        ledger.step(*args)
        for c in histories:
            c.step(*args)
    result = ledger.expand()
    assert result==[c.extract([]) for c in histories]
    return result


class Populations(TestCase):
    def test_collision(self):
        a,b = example(True),example(False)
        for m in range(256):
            if m&14!=14:
                self.assertEqual(a[m],b[m])
            else:
                self.assertEqual(a[m],[0,80,0,0,0])
                self.assertEqual(b[m],[0,84,0,0,0])

    def test_equal_price(self):
        ledger = Ledger(EDGES,"local",[])
        root = Cell({(0,1):0})
        for t in range(1,4):
            books = frame()
            books[1].full[0] = books[2].full[0] = 110
            if t>1:
                books[0].full[0] = 110
            ledger.step(t,[],books,root,[0]*8,[0]*8,True)
        self.assertEqual(ledger.expand()[6][1],28)
        self.assertEqual(ledger.old[0][110,2],HAS[1])
        self.assertEqual(ledger.old[0][110,4],HAS[2]&~HAS[1])
        self.assertEqual(ledger.old[0][110,1],HAS[0]&~(HAS[1]|HAS[2]))
        self.assertEqual(cheaper(ledger.old[0],110),ALL&~(HAS[0]|HAS[1]|HAS[2]))
        self.assertEqual(prices(ledger.old[0],{}),(ledger.old[0],0))

    def test_stable_inbox(self):
        root = Cell({(0,1):0})
        ledger = Ledger(EDGES,"matched",[93])
        histories = [Stable("matched",EDGES,m) for m in range(256)]
        for t in range(1,145):
            books = frame()
            if t<4:
                books[1].parts = [(0,0,3,300,35,100)]
                books[2].index = index([B])
                books[2].full[0] = 98
            orders = [(93,0,97,INF,True)] if t==3 else []
            args = t,orders,books,root,[0]*8,[0]*8,True
            ledger.step(*args)
            for c in histories:
                c.step(*args)
        self.assertEqual(ledger.expand(),[c.extract([93]) for c in histories])
        self.assertEqual([row[0] for row in ledger.expand()],[int(m&6==6) for m in range(256)])
        self.assertEqual(ledger.expand()[2][3:],[1,1])

    def test_partition(self):
        parts = split([("piece",7,HAS[0]),("piece",8,HAS[1]),("piece",9,HAS[1])])
        self.assertEqual(len(parts),4)
        self.assertEqual(sum(parts.values()),ALL)
        self.assertEqual(parts[()],ALL&~(HAS[0]|HAS[1]))
