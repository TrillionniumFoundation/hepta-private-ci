from decimal import Decimal as D
from itertools import product
from random import Random
from fractions import Fraction as F
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from .gradient import Row,normalize
from .verify import Bench,FRAME,MAX,reference
from .native import Trial,build


class Test(TestCase):
    def test_gradient(self):
        for prefix in product(range(3),repeat=3):
            row = Row((4,0,1))
            for label in prefix:
                row.learn(label,None)
            expected = tuple(v+prefix.count(i) for i,v in enumerate((5,1,2)))
            self.assertEqual(row.raw["variable"],normalize(expected))
            for v in row.raw.values():
                self.assertEqual(sum(v),1)
                self.assertGreater(min(v),0)

    def test_steps(self):
        row = Row((0,0,0))
        row.learn(1,None)
        self.assertEqual(row.raw["variable"][1],F(1,2))
        self.assertEqual(row.raw["brier64"][1],F(1,3)+F(2,3*64))
        self.assertLess(row.raw["logit64"][1],row.raw["brier64"][1])

    def test_native(self):
        rand = Random(427)
        with TemporaryDirectory() as d:
            functions,_,_ = build(Path(d))
            def test(msg,room=24):
                expected = reference(msg,room)
                guard = Trial(msg,room)
                for fn in functions.values():
                    guard.invoke(fn,expected)
                return expected[0]
            for v in (0,1):
                m = FRAME.pack(1,1,1,v)
                self.assertEqual(test(m[:-1]),102)
                self.assertEqual(test(m,23),102)
                self.assertEqual(test(m),0)
                self.assertEqual(test(FRAME.pack(MAX-2,1,1,v)),0)
                self.assertEqual(test(FRAME.pack(MAX-3,1,1,v)+b"\0"),0)
                self.assertEqual(test(FRAME.pack(MAX-2,1,1,v)+b"\0"),103)
                self.assertEqual(test(FRAME.pack(MAX,MAX,MAX,v)),103)
                self.assertEqual(test(FRAME.pack(0,1,1,v)),100)
                self.assertEqual(test(FRAME.pack(1,1,1,2)),100)
                self.assertEqual(test(m+b"\x01\x00\x02\x03"),101)
                for _ in range(100):
                    msg = FRAME.pack(*(rand.randint(1,4000) for i in range(3)),v)
                    test(msg+bytes(rand.randrange(3) for _ in range(rand.randrange(50))),30)
            bench = Bench(functions)
            row = Row((1,2,3))
            for y in [0,2,1]*10:
                row.learn(y,bench)
            row.finish(bench)
            self.assertEqual(bench.counts["single"],bench.counts["batch_events"])

    def test_synthetic_fit_to_score(self):
        from types import SimpleNamespace as NS
        from ..direct_cancel_read.task import account_split
        from ..direct_cancel_memory.replay import count_table,PANELS,CELLS
        from .replay import fit,select,score,reference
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
        anchor = reference(fixture,False,tables)[0]
        with TemporaryDirectory() as d:
            functions,_,_ = build(Path(d))
            plans,traces,_ = select(fixture,False,tables,Bench(functions),anchor)
        audit = score(fixture,False,known,traces,plans["bills"])
        self.assertEqual(audit["audit"]["details"],2)
