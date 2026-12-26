from itertools import product
from types import SimpleNamespace
from unittest import TestCase
from ..direct_flight_half.test_half import B,EDGES
from ..direct_flight_hint.history import index
from ..direct_flight_witness.price import Cell,INF
from .bounds import Panel,score,combine,select,slots,SHIFTS


class Certificates(TestCase):
    def test_conflict(self):
        events = [[65,1],[66,1],[67,2],[68,3]]
        rows = [[k,0,0,0] for k in (1,2,4,8,0,0)]
        change,best,union = slots(0,events,rows)
        self.assertEqual((change,best,union),({2:2,3:3},13,15))
        self.assertEqual(best.bit_count(),max(
            ((rows[a][0]&3)|(rows[b][0]&4)|(rows[c][0]&8)).bit_count()
            for a,b,c in product(SHIFTS,repeat=3)))
        with self.assertRaises(ValueError):
            slots(1,events,rows)

    def test_daily(self):
        rows = [[1,120,10,1],[0,0,0,1],[1,300,0,1],[1,320,0,1],[0,3,0,1],[0,4,0,1]]
        other = [[2*e,500-w,10-z,q] for e,w,z,q in rows]
        self.assertEqual([select(rows,0,j) for j in range(4)],[0,0,0,2])
        for j in range(4):
            pair = [rows[select(rows,0,j)],other[select(other,1,j)]]
            self.assertEqual(score(combine(pair))[j],
                             max(score(combine(p))[j] for p in product(rows,other)))
        with self.assertRaises(ValueError):
            combine([rows[0],rows[0]])

    def test_live_choice(self):
        panel = Panel(EDGES,[93])
        for d in range(12):
            tape = []
            root = Cell({(0,1):0})
            for i in range(12):
                books = [SimpleNamespace(own={},full={},parts=[],index={}) for _ in range(8)]
                if d==0:
                    books[1].parts = [(0,0,3,300,35,100)]
                    books[3].index = index([B])
                orders = [(93,0,120,INF,True)] if not d and i==2 else []
                tape.append((12*d+i+1,orders,books,root,[0]*8,[0]*8,False))
            panel.solve(tape,d,d%2)
        self.assertEqual(panel.slot.root.sales,[[93,10]])
        self.assertEqual(panel.rotation.root.sales,[])
        state = panel.finish(panel.rotation.extract([93]))
        self.assertEqual(state["choices"],[[0,0,1]])
        self.assertEqual(combine(state["slot"])[0],1)
        self.assertEqual(combine(state["daily"][0])[0],1)
