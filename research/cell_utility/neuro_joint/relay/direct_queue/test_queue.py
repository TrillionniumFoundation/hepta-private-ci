import unittest
from datetime import datetime,timedelta
from fractions import Fraction as F
from itertools import product
from .state import State,announce,confirm,receive
from .replay import calendar,route,ZERO
from .bench import numeric
from .score import records
from ..direct_repeated.study import ranking


def mock(times,rewards):
    base = datetime(2025,1,1)
    def stamp(s):
        return (base+timedelta(seconds=s)).isoformat()
    return {"a":[[dict(start_time=stamp(t[0]),end_time=stamp(t[1]),reward_info=dict(reward=z))
                  for t,z in zip(times,rewards,strict=True)] for _ in range(3)]}


class TestQueue(unittest.TestCase):
    def test_matching(self):
        requests = [announce(j,i) for j in (0,455,9999) for i in range(3)]
        responses = {confirm(q,z) for q in requests for z in (0,1)}
        self.assertEqual(len(responses),2*len(requests))
        for q in requests:
            for z in (0,1):
                self.assertEqual(receive(q,confirm(q,z)),z)
        with self.assertRaises(ValueError):
            receive(requests[0],confirm(requests[3],1))
        with self.assertRaises(ValueError):
            receive(requests[1],b"\x03")
        with self.assertRaises(ValueError):
            announce(10000,0)

    def test_no_peeking(self):
        data = mock([(0,99),(1,99),(2,99),(3,99)],(1,0,0,0))
        for row in data["a"]:
            for ep in row:
                del ep["reward_info"]
        info,path,_ = route(data,data,calendar(data,ZERO),None,True,0)
        self.assertEqual((info["late"],info["consumed"]),(4,0))
        self.assertEqual([i for _,_,i,_,_ in path],[0]*4)
        info,_,_ = route(data,data,calendar(data,ZERO),None,False,None)
        self.assertEqual(info["missing"],4)

    def test_crossed_receipts(self):
        data = mock([(0,4),(1,2),(2,3),(4,4)],(1,0,1,0))
        dates = calendar(data,ZERO)
        info,actions,events = route(data,data,dates,None,True,0)
        self.assertEqual((info["receipt_at_release"],info["consumed"]),(2,3))
        self.assertEqual([i for _,_,i,_,_ in actions],[0,0,1,1])
        self.assertEqual([e[-1] for e in events if e[0]],[0,1,1])
        self.assertEqual(info["held"]["visible_sum"],4)
        info,_,_ = route(data,data,dates,None,False,60)
        self.assertEqual(info["late"],4)
        with self.assertRaises(ValueError):
            route(data,data,dates[:1]+dates,None,False,None)

    def test_inversion_and_tied_starts(self):
        data = mock([(2,2),(2,2),(3,3),(1,1)],(1,1,0,1))
        info,actions,_ = route(data,data,calendar(data,ZERO),None,False,0)
        self.assertEqual((info["release_ties"],info["held"]["visible_by_nominal_fourth"]),(1,0))
        row = records(data,actions,1)[0]
        self.assertEqual((row["last"],row["nominal_fourth"],row["net"]),(0,1,F(29,10)))
        self.assertEqual(row["agent_cost_unavailable"],4)

    def test_exact_small_sequences(self):
        for sequence in product(product(range(3),(0,1)),repeat=4):
            s = State(None)
            n,h = [0]*3,[0]*3
            for i,z in sequence:
                n[i] += 1
                h[i] += z
                s.observe("A",i,z)
                for k,m in (("A",2),("B",1),(None,1)):
                    self.assertEqual(s.action(k),ranking([F(1+m*y,2+m*x) for x,y in zip(n,h)])[0])

    def test_numeric(self):
        stream = [(0,0,0,-1),(1,0,0,0),(0,0,1,-1)]
        for bp in (False,True):
            self.assertEqual(numeric([(3,stream)],bp),[.5,.5,.5,.25,.5,.5])


if __name__=="__main__":
    unittest.main()
