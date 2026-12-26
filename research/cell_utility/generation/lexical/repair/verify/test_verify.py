"""Exhaustive synthetic boundary checks without invoking a real device."""
import unittest

from ..fit import Policy,hand,SUBSETS,HEALTHY
from ..queries.policy import OBS
from .study import MODES,protocol

MODEL = Policy(True,hand)


def example(bits,mode,drop=False,prefix_only=False):
    stream = protocol(MODEL,mode)
    needed = set(SUBSETS[hand(bits)])
    history = []
    executed = []
    response = None
    while True:
        try:
            request,i = stream.send(response)
        except StopIteration as outcome:
            return outcome.value,history,tuple(executed)
        if request=="ask":
            response = tuple(bits[j] for j in OBS[i])
        elif request=="execute":
            if prefix_only and i==7:
                return i,history,tuple(executed)
            if not drop or executed:
                needed.remove(i)
            executed.append(i)
            response = None
        elif request=="verify":
            response = not needed
        else:
            raise AssertionError("unknown request")
        history.append((request,i,response))


class Protocol(unittest.TestCase):
    def test_all_bits(self):
        for value in range(256):
            bits = tuple(bool(value&(1<<i)) for i in range(8))
            target = SUBSETS[hand(bits)]
            for mode in MODES:
                success,h,executed = example(bits,mode)
                self.assertTrue(success)
                self.assertEqual(executed,target)
                self.assertEqual(h[-1],("verify",None,True))
                if mode=="last":
                    self.assertEqual(6+len(target)-len(h),int(7 not in target))

    def test_identical_answers_when_request_is_missed(self):
        before = list(HEALTHY)
        before[2] = not HEALTHY[2]
        alternative = before.copy()
        alternative[5] = not HEALTHY[5]
        branch_a = example(before,"last",drop=True,prefix_only=True)
        branch_b = example(alternative,"last",prefix_only=True)
        self.assertEqual(branch_a,branch_b)
        self.assertEqual(branch_a[0],7)
        self.assertNotEqual(hand(before),hand(alternative))
