from types import SimpleNamespace
from unittest import TestCase
from ..direct_flight_half.test_half import B,EDGES
from ..direct_flight_witness.price import Cell,INF
from ..direct_flight_hint.history import index
from ..direct_flight_cooperate.game import MASKS
from .match import receiver,origin,Stable,check_cover


def market(mask,key):
    model = Stable(key,EDGES,mask)
    root = Cell({(0,1):0})
    row = (0,0,3,300,35,100)
    empty = [SimpleNamespace(own={},full={},parts=[],index={}) for _ in range(8)]
    supply = [SimpleNamespace(own={},full={},parts=[],index={}) for _ in range(8)]
    supply[1].parts = [row]
    supply[2].index = index([B])
    supply[3].full = {0:98}
    for t in range(1,4):
        orders = [(93,0,97,INF,True)] if t==3 else []
        model.step(t,orders,supply if t<3 else empty,root,[0]*8,[0]*8,False)
    return int(bool(model.root.sales))


class TestMatch(TestCase):
    def test_assign(self):
        for d in range(12):
            self.assertEqual({receiver(i,d) for i in range(1,8)},set(range(1,8)))
            for i in range(1,8):
                self.assertNotEqual(receiver(i,d),i)
                self.assertEqual(origin(receiver(i,d),d),i)
        for i in range(1,8):
            self.assertEqual(len({receiver(i,d) for d in range(6)}),6)

    def test_market(self):
        local = [[market(m,"local")] for m in MASKS]
        paired = [[market(m,"matched")] for m in MASKS]
        self.assertEqual(local,[[0]]*256)
        self.assertEqual(paired,[[int(m&6==6)] for m in MASKS])
        self.assertEqual(check_cover(paired,local,local),1)
        paired[70][0] = 0
        with self.assertRaises(ValueError):
            check_cover(paired,local)

    def test_competing_owner(self):
        # Seven peers can simultaneously advertise the same slot, including
        # when a prior cheaper public value is already present.
        seen = Stable("matched",EDGES,255)
        empty = [SimpleNamespace(own={},full={},parts=[],index={}) for _ in range(8)]
        root = Cell({(0,1):0})
        empty[0].full[0] = 99
        seen.step(1,[],empty,root,[0]*8,[0]*8,False)
        for i in range(1,8):
            empty[i].parts.append((0,0,3,300,35+i,100))
        seen.step(2,[],empty,root,[0]*8,[0]*8,False)
        for i in range(1,8):
            self.assertEqual(seen.seen[i][0][-2],35+origin(i,0))
        seen.step(3,[],empty,root,[0]*8,[0]*8,True)
        self.assertEqual(seen.root.history.issued,7)
