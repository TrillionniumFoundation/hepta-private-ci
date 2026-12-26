from itertools import product
import unittest
from ..direct_flight_grant.grant import Right
from ..direct_flight_float.ledger import TIMES
from .admission import (account, describe, bound, plans, upper, CAPS, POLICIES, serve, HOLD)
from .study import eligibility, measure, compact, restore


def item(j=8, buyer=1, senders=(2,)):
    return describe(Right(j,buyer,buyer,70,tuple((12*(j//48)+1,s,50) for s in senders)))


class Admission(unittest.TestCase):
    def test_thresholds(self):
        x = item()
        self.assertEqual(bound(x,"instant"),1023)
        self.assertEqual(bound(x,"close"),9023)
        for mode, cap in (("instant",1535),("close",9535)):
            self.assertEqual(serve([x],[3],cap-1,mode,"visible")[0],0)
            self.assertEqual(serve([x],[3],cap,mode,"visible")[0],1)
            self.assertEqual(serve([x],[3],cap,mode,"refill")[0],0)
        self.assertEqual(eligibility(2,440,46),[0,0])
        self.assertEqual(eligibility(2,440,47),[0,1])
        self.assertEqual(eligibility(3,200,40),[1,0])

    def test_no_free_advance(self):
        a, b, c = item(),item(buyer=3),item(j=9,buyer=3)
        self.assertEqual(serve([a,b],[3,3],1535,"instant","visible")[0],1)
        self.assertEqual(serve([a,c],[3,3],1535,"instant","visible")[0],3)
        self.assertEqual(serve([a,c],[2,3],1535,"instant","visible")[0],1)
        self.assertEqual(serve([a,c],[3,3],1608,"instant","quota")[0],1)
        d = item(j=56,buyer=3)
        self.assertEqual(serve([a,d],[3,3],9535,"close","visible")[0],3)
        self.assertEqual(serve([a,d],[3,3],9535,"next_close","visible")[0],1)

    def test_no_calls_on_denial(self):
        class Forbidden:
            def __getitem__(self,i):
                raise AssertionError("read a denied result")
        events = [item()]
        off = account(events,Forbidden(),500,"instant","visible",42,35)
        self.assertEqual((off[5],off[16],off[19]),(1,0,1))
        denied = account(events,Forbidden(),512,"instant","visible",42,35)
        self.assertEqual((denied[4],denied[7],denied[10],denied[12],denied[16]),(1,1,0,13,-90))
        empty = account([],Forbidden(),512,"instant","visible",42,35)
        self.assertEqual((empty[1],empty[4],empty[16],empty[19]),(1,0,-77,0))

    def test_different_cost(self):
        early, late = item(senders=(2,3,4,5,6,7)), item(buyer=3,senders=(0,))
        candidates = [early,late]
        self.assertEqual(serve(candidates,[3,3],1600,"instant","visible")[0],1)
        prices = plans(candidates,{3:42},35,"instant")
        self.assertGreater(prices[1][0],prices[2][0])
        self.assertGreater(prices[1][1],prices[2][1])
        self.assertEqual(upper(prices,1600),[1,1])
        self.assertEqual(bound(item(buyer=0, senders=(1,2,3,4,5,6,7)),"instant"),1096)

    def test_all_paths(self):
        items = [item(),item(56,3,(0,4))]
        paths = list(product(range(4),range(6)))
        for mode in TIMES:
            costs = plans(items,{3:42,51:42},42,mode)
            values = [measure(items,paths,costs,b,mode,84,42) for b in CAPS]
            record = compact(dict(info={"absolute":dict(outside=[0,0],methods={mode:dict(values=values)})}))
            for j,b in enumerate(CAPS):
                a,c,kernels = restore(record,"absolute",mode,b)
                self.assertEqual([a,c],values[j][:2])
                self.assertEqual([list(k) for k in kernels],values[j][2:])
