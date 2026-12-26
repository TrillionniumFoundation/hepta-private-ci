import unittest
from ..direct_flight_grant.grant import Right
from ..direct_flight_float.ledger import ledger, RATES, TIMES
from .dynamic import (solve, shape, inspect, realize, enumerate_paths, crosscheck,
                      test_witness as check_route, capacity, MAX_STATES)


def one(day, buyer, slot):
    seller = (buyer+1) % 8
    return Right(day*48+8, buyer, slot, 60, ((day*12+1,seller,50),))


def synthetic():
    events = [one(day, i, i) for day in range(12) for i in range(8)]
    counts = shape(events)
    if enumerate_paths(events, counts) is not None:
        raise ValueError("path count must be bounded")
    report = {}
    for when in TIMES:
        r = solve(events, {}, 42, 8000, when)
        check_route(events, {}, 42, 8000, when, r)
        report[when] = r
    return report


class Reserve(unittest.TestCase):
    def test_mixture(self):
        events = [one(0,1,3), one(1,1,4)]
        paths = enumerate_paths(events,shape(events))
        def peak(trace):
            return inspect(ledger(realize(events,trace),{},42,8000,"close"))[0]
        self.assertEqual([peak(s) for s in ((2,2),(3,3),(2,3))],[2114,9036,10072])
        answer = solve(events,{},42,8000,"close")
        self.assertEqual(answer["peak"],10072)
        self.assertEqual(answer["loss"],2114)
        crosscheck(paths,{},42,8000,"close",answer)

    def test_competing(self):
        events = [one(0,0,1),Right(8,2,2,70,((1,1,60),(2,0,40))),
                  Right(575,4,2,90,((133,0,80),(143,6,60)))]
        paths = enumerate_paths(events,shape(events))
        self.assertEqual(len(paths),144)
        prices = {3:42, 7:84, 571:48}
        for rate in RATES:
            for when in TIMES:
                r = solve(events,prices,60,rate,when)
                crosscheck(paths,prices,60,rate,when,r)
                check_route(events,prices,60,rate,when,r)

    def test_full(self):
        for i,r in enumerate(synthetic().values()):
            self.assertEqual(r["states"], MAX_STATES[i])
            self.assertLessEqual(r["peak"], capacity(8000, TIMES[i]))
        self.assertEqual([capacity(8000,k) for k in TIMES],[4028461,4028461,4092461,4796461])

    def test_empty(self):
        for k in TIMES:
            r = solve([], {3:42}, 35, 8000, k)
            self.assertEqual((r["peak"],r["before"],r["loss"]),(77,42,77))
            check_route([],{3:42},35,8000,k,r)
