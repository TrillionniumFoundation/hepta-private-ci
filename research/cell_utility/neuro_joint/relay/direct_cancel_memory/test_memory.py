from fractions import Fraction as F
from types import SimpleNamespace as NS
from itertools import combinations,product
from unittest import TestCase
from ..direct_cancel_read.task import Case,truth
from ..direct_cancel_cells.model import LABELS,loss
from ..direct_cancel_graph.edges import summarize
from .memory import Memory,TOPOLOGY,conditional,observe


KEYS = (("A","2024-05-14"),("B","2024-05-15"),("C","2024-05-15"))
EMPTY = summarize({})


class Test(TestCase):
    def test_posterior(self):
        outcomes = ("flying","available","cancelled")
        for count in range(4):
            for subset in combinations(KEYS,count):
                for vals in product(outcomes,repeat=count):
                    for base in (False,True):
                        seen = dict(zip(subset,vals))
                        case = Case(KEYS,3,base,False,False)
                        got = conditional(case,EMPTY,seen)
                        expected = [F(0)]*3
                        for extra in product(outcomes,repeat=3-count):
                            label = truth(base,vals+extra)
                            expected[LABELS.index(label)] += F(1,3**(3-count))
                        self.assertEqual(got,tuple(expected))

    def test_epoch(self):
        case = Case(KEYS[:1],1,False,False,False)
        initial = {KEYS[0]:"available"}
        tools = NS(get_flight_status=lambda *x:"flying")
        self.assertEqual(observe(tools,case,initial)[0],"decline")
        self.assertEqual(observe(tools,case,{})[0],"refer")
        m = Memory(initial,{k:summarize(initial) for k in TOPOLOGY})
        with self.assertRaises(ValueError):
            m.purchase(tools,case)
        self.assertEqual(m.live,initial)

    def test_purchases(self):
        m = Memory({},{k:EMPTY for k in TOPOLOGY})
        case = Case(KEYS,3,False,False,False)
        tools = NS(get_flight_status=lambda *x:"flying" if x==KEYS[1] else "available")
        first = m.predict(case)
        self.assertEqual(first[2],0)
        self.assertGreater(loss(first[0]["ring",1,"live"],"refer"),0)
        self.assertEqual(m.purchase(tools,case)[2:],(2,2))
        second = m.predict(case)
        self.assertEqual(second[2],2)
        self.assertEqual(loss(second[0]["ring",1,"live"],"refer"),0)
        before = m.new
        self.assertEqual(m.purchase(tools,case)[2:],(2,0))
        self.assertEqual(m.new,before)
        self.assertNotIn(KEYS[-1],m.live)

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
