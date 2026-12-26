from fractions import Fraction as F
import unittest
from ..direct_queue.test_queue import mock
from ..direct_queue.replay import calendar,ZERO
from ..direct_reserve_choice.execute import schedule
from prefix import root
from .dispatch import MODES,trial
from .code import encode,decode,POLL,PLAIN,REPORT


class Stream(unittest.TestCase):
    def test_all(self):
        for prev in range(-1,152):
            codes = set()
            for tick in range(max(0,prev),152):
                for kind in (POLL,PLAIN,REPORT):
                    if prev==tick and kind==POLL:
                        continue
                    raw = encode(prev,tick,kind)
                    self.assertEqual(decode(prev,raw),(tick,kind))
                    self.assertNotIn(raw,codes)
                    self.assertEqual(len(raw),1 if tick-prev<70 else 2)
                    codes.add(raw)

    def test_invalid(self):
        for raw in (b"",bytes([211]),bytes([210,5]),bytes([210,152]),bytes([213]),bytes([0]),bytes([1,1])):
            with self.assertRaises(ValueError):
                decode(0,raw)

    def test_actual(self):
        tasks = mock([(0,2),(1,3),(2,3),(3,4)],(1,0,0,1))
        tasks["B"] = mock([(0,0),(1,4),(5,5),(6,7)],(0,1,1,0))["a"]
        dates = calendar(tasks,ZERO)
        priors = (F(2,3),F(1,2),F(1,2))
        for lag in (0,3,None):
            _,_,expected,_ = schedule(tasks,dates,priors,True,lag,2,60,False)
            signatures = []
            for policy in MODES:
                row,clock = trial(policy,dates,tasks,priors,lag,2,True)
                if policy!="fixed":
                    self.assertEqual(row["actions"],root(expected))
                    signatures.append(row["delivered_values"])
                else:
                    self.assertEqual(row["polls"],0)
                if policy=="eager":
                    self.assertEqual(row["deferred"],0)
                self.assertEqual(row["total"],row["control"]+row["assignment"]+row["payload"])
            self.assertEqual(len(set(signatures)),1)


if __name__=="__main__":
    unittest.main()
