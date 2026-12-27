from collections import Counter,defaultdict
from fractions import Fraction as F
from itertools import product
from unittest import TestCase
from ..direct_cancel_cells.model import LABELS,loss
from .blend import State,geometry,identity,combine,objective
from .replay import stream_score,summarize


A = F(1,2),F(1,2),F(0)
B = F(1),F(0),F(0)


class Test(TestCase):
    def test_project(self):
        state = State()
        state.observe(A,B,"decline")
        self.assertEqual(state.weights()["ridge_zero"],0)
        self.assertEqual(state.unbounded["zero"],-F(1,3))
        state.observe(A,B,"refer")
        self.assertEqual(state.weights()["ridge_zero"],0)
        self.assertEqual(state.weights()["projected_zero"],F(1,4))

    def test_gap(self):
        for seq in product(LABELS,repeat=4):
            for p,b in ((A,A),(A,B),(B,A)):
                state = State()
                terms = []
                for y in seq:
                    x = state.weights()["ridge_zero"]
                    c,g = geometry(p,b,y)
                    delta = loss(combine(p,b,x),y)-loss(p,y)
                    self.assertEqual(delta,objective(c,g,x))
                    terms.append((c,g,x))
                    state.observe(p,b,y)
                v = identity(terms,"zero")
                self.assertLessEqual(v["observed"],v["bound"])

    def test_selective(self):
        state = State()
        trace = []
        labels = {}
        for i,y in enumerate(["decline","refer","refer","decline","refer"]):
            buy = i%4==0
            trace.append((i,0,A,B,state.weights(),y if buy else None,int(buy)))
            labels[i] = y
            if buy:
                state.observe(A,B,y)
        counts = stream_score(trace,labels,defaultdict(Counter))
        self.assertEqual(counts["labels"],2)
        self.assertNotEqual(counts["ridge_zero/missing"],0)
        report = summarize({("full",0):trace},labels)
        self.assertEqual(report["status"],2)
        labels[0] = "refer"
        with self.assertRaises(ValueError):
            summarize({("full",0):trace},labels)

    def test_synthetic_fit_to_score(self):
        from types import SimpleNamespace as NS
        from ..direct_cancel_read.task import account_split
        from .replay import fit,select,score,count_table,PANELS,CELLS
        accounts = [str(x) for x in range(335)]
        train,held = account_split(accounts)
        roster = {str(i):u for i,u in enumerate([min(train)]+sorted(held))}
        def reservation(k):
            return NS(user_id=roster[k],reservation_id=k,status=None,
                      created_at="2024-01-01T00:00:00",cabin="economy",insurance="no",
                      flights=[NS(flight_number="A",date="2024-05-14")])
        tools = NS(get_reservation_details=reservation,get_flight_status=lambda a,b:"flying")
        fixture = NS(accounts=accounts,roster=roster,tools=tools)
        from ..direct_cancel_graph.edges import owner
        from ..direct_cancel_graph.replay import allowed
        key = ("A","2024-05-14")
        base = {k:dict(trained=[count_table({key:"flying"} if i==owner(min(train)) and
                allowed(key,k) else {}) for i in CELLS]) for k in PANELS}
        training,tables,known = fit(fixture,False,dict(details=1,status=1,panels=base))
        plans,traces,_ = select(fixture,False,tables)
        audit = score(fixture,False,known,traces)
        self.assertEqual(audit["audit"]["details"],2)
