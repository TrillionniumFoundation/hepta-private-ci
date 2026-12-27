from fractions import Fraction as F
from unittest import TestCase
from .transport import (Link,exchange,merge,volume,restore,difference,
                        CELLS,PERIODS,TOPOLOGY,CONTENTS,summarize)


def sample(i):
    return {p:(i,2*i,3*i) for p in PERIODS}


class Test(TestCase):
    def test_barrier(self):
        priors = [sample(i) for i in CELLS]
        for top in TOPOLOGY:
            link = Link(priors,top,8)
            for j in range(1,29):
                own = [sample(j*i) for i in CELLS]
                link.finish(j,own)
                for i in CELLS:
                    b = j//8*8
                    x = sample(b*((i-1)%8 if top=="ring" else 28-i))
                    self.assertEqual(link.remote["status"][i],x)
                    self.assertEqual(link.remote["volume"][i],restore(volume(x),priors[i]))
            self.assertEqual(link.bill["rounds"],3)
            self.assertEqual(link.bill["sync"],3*(368 if top=="ring" else 644))

    def test_control(self):
        a = sample(41)
        b = restore(volume(sample(4)),a)
        for p in PERIODS:
            self.assertEqual(sum(b[p]),24)
            for v,w in zip(a[p],b[p]):
                self.assertEqual(F(v+1,sum(a[p])+3),F(v+w+1,sum(a[p])+sum(b[p])+3))
        with self.assertRaises(ValueError):
            difference(sample(0),a)

    def test_idle(self):
        for top in TOPOLOGY:
            link = Link([sample(1)]*8,top,1)
            link.finish(1,[sample(0)]*8)
            self.assertEqual(link.bill["all_empty"],1)
            self.assertEqual(link.bill["empty_senders"],8)
            self.assertEqual(sum(link.bill["load"]),2*link.bill["sync"])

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
        plans,traces,_ = select(fixture,False,tables,anchor)
        audit = score(fixture,False,known,traces,plans["bills"])
        self.assertEqual(audit["audit"]["details"],2)
