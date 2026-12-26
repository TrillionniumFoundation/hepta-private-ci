from itertools import permutations
from math import comb
from unittest import TestCase
from types import SimpleNamespace
from ..direct_flight_half.test_half import B,EDGES
from ..direct_flight_witness.price import Cell,INF
from ..direct_flight_hint.history import index
from .game import Supply,graph,guards,summarize,MASKS,BITS,ORDERS


def books():
    data = [SimpleNamespace(parts=[],full={},own={},index={}) for i in BITS]
    data[1].parts.append((0,0,3,300,35,100))
    data[2].index = index([B])
    return data


class TestGame(TestCase):
    def test_permutations(self):
        values = [int(m&6==6)-int(m&7==7)+m.bit_count()%2 for m in MASKS]
        source = graph(values)
        earned = [0]*8
        fell = 0
        for order in permutations(range(8)):
            mask = 0
            drop = False
            for i in order:
                step = values[mask|1<<i]-values[mask]
                earned[i] += step
                mask |= 1<<i
                drop |= step<0
            fell += int(drop)
        self.assertEqual(source["marginal"],earned)
        self.assertEqual(source["drops"],fell)
        for j,counts in enumerate(source["levels"]):
            self.assertEqual(sum(counts),comb(8,j)*(8-j))

    def test_substitutes(self):
        records = [[int(bool(m&3)),0,0,0,0] for m in MASKS]
        out = summarize(records,True)
        self.assertEqual(out["games"]["hits"]["marginal"],[ORDERS//2]*2+[0]*6)
        self.assertEqual(out["games"]["hits"]["pair"],[64,1728,0])
        self.assertEqual(guards(records),[3,7,1,1])
        records[7][0] = 0
        with self.assertRaises(ValueError):
            summarize(records,True)

    def test_complements(self):
        values = [int(m&6==6) for m in MASKS]
        self.assertEqual(graph(values)["pair"],[0,1728,64])
        self.assertEqual(guards([[v] for v in values]),[-1,8,1,1])

    def test_empty_full_root(self):
        root = Cell({(0,1):0})
        root.add([B])
        for mask in (0,1,2,3,4,6,7,253,254,255):
            model = Supply("learn2",EDGES,mask)
            for t in range(1,145):
                orders = [(93,0,120,INF,True)] if t==3 else []
                model.step(t,orders,books() if t<=2 else [SimpleNamespace(
                    parts=[],full={},own={},index={}) for _ in BITS],root,[0]*8,[0]*8,False)
            self.assertEqual(model.extract([93])[0],int(bool(mask&2 and mask&5)))
