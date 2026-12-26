import unittest
from itertools import product
from fractions import Fraction as F
from ..direct_queue.replay import calendar,ZERO
from ..direct_queue.test_queue import mock
from ..direct_reserve_choice.execute import schedule
from .dynamic import Flow,sweep
from .replay import replay


class DP(unittest.TestCase):
    def test_fixed_slot(self):
        for lag in (0,1,None):
            for keyed in (False,True):
                for z in product((0,1),repeat=4):
                    tasks = mock([(0,1),(1,1),(1,2),(3,3)],z)
                    dates = calendar(tasks,ZERO)
                    rate = [F(2,3),F(1,2),F(1,4)]
                    actions = schedule(tasks,dates,rate,keyed,lag,2,60,False)[2]
                    flow = Flow(tasks,dates,actions,rate,2,keyed,lag)
                    optimum,stats = sweep(flow)
                    candidates = []
                    for path in product(range(8),repeat=3):
                        obj = bytes((0,*path))
                        try:
                            result = replay(flow,obj)
                        except ValueError as e:
                            if str(e)!="nonempty":
                                raise
                            continue
                        if result is not None:
                            candidates.append((*result[:2],obj))
                    self.assertEqual(min(candidates),optimum["few"])
                    self.assertEqual(min(candidates,key=lambda v:(v[1],v[0],v[2])),optimum["cheap"])
                    self.assertIsNone(stats["open_after"])

    def test_cap(self):
        tasks = mock([(0,1),(1,1),(2,2),(3,3)],(1,0,0,1))
        dates = calendar(tasks,ZERO)
        rate = (F(1,2),)*3
        actions = schedule(tasks,dates,rate,True,None,2,60,False)[2]
        result,stats = sweep(Flow(tasks,dates,actions,rate,2,True,None),0)
        self.assertIsNone(result)
        self.assertEqual(stats["open_after"],0)


if __name__=="__main__":
    unittest.main()
