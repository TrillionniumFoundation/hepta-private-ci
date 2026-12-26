"""Synthetic exhaustive tests independent of the public simulation archive."""
from functools import lru_cache
import math
import unittest

from ..fit import HEALTHY,Policy,hand,SUBSETS
from .policy import FIVE,OBS,OPS,SCHEDULES,active,optimal,plan,recovery

MODEL = Policy(True,hand)


def shortest_dp(sent):
    """An independent cap-constrained decision-tree recursion, no permutations."""
    weights = tuple(len(set(sent)&set(ops)) for ops in OPS)

    @lru_cache(maxsize=None)
    def solve(groups,cap):
        if not groups:
            return 0
        if cap<2:
            return math.inf
        n = sum(weights[g] for g in groups)
        outcomes = []
        for g in groups:
            required = 2 if g==3 else 1
            if len(groups)==1 and (g==3 or n==1) and required+1<=cap:
                outcomes.append(n*(required+1))
            others = tuple(i for i in groups if i!=g)
            if required+2<=cap:
                outcomes.append(n+weights[g]*(1+required)+solve(others,cap-1))
        return min(outcomes,default=math.inf)
    for cap in range(2,10):
        cost = solve(tuple(g for g in FIVE if weights[g]),cap)
        if math.isfinite(cost):
            return cap,cost
    raise AssertionError("infeasible")


def answers(row,groups=FIVE):
    return {g:tuple(row[i] for i in OBS[g]) for g in groups}


class Protocol(unittest.TestCase):
    def test_optional_queries_and_strict(self):
        for n in range(256):
            row = tuple(bool(n&(1<<i)) for i in range(8))
            required = SUBSETS[hand(row)]
            for groups in SCHEDULES.values():
                plan_result = plan(MODEL,answers(row,groups))
                self.assertTrue(set(required)<=set(plan_result))
                for g in groups:
                    for i in OPS[g]:
                        self.assertEqual(i in plan_result,i in required)
                for g in set(FIVE)-set(groups):
                    self.assertTrue(set(OPS[g])<=set(plan_result))
                if len(groups)==5:
                    self.assertEqual(plan_result,required)

    def test_independent_dynamic_program(self):
        count = 0
        for i in range(256):
            bits = tuple(bool(i&(1<<j)) for j in range(8))
            sent = SUBSETS[hand(bits)]
            if sent:
                self.assertEqual(optimal(sent)[:2],shortest_dp(sent))
                count += 1
        self.assertEqual(count,255)

    def test_single_omission(self):
        worst = 0
        count = 0
        for i in range(256):
            bits = tuple(bool(i&(1<<j)) for j in range(8))
            sent = SUBSETS[hand(bits)]
            for j in sent:
                residual = list(HEALTHY)
                # Reverse lookup the affected public symptom.
                symptom = (0,1,2,3,4,6,7,5,5)[j]
                residual[symptom] = not HEALTHY[symptom]
                state = answers(residual)
                for method in ("full","touched","selective"):
                    stream = recovery(MODEL,sent,method)
                    requested = []
                    try:
                        g = next(stream)
                        while True:
                            requested.append(g)
                            g = stream.send(state[g])
                    except StopIteration as end:
                        final = end.value
                    self.assertEqual(final,(7,8) if j in (7,8) else (j,))
                    self.assertEqual(len(requested),len(set(requested)))
                    if method=="selective":
                        self.assertTrue(set(requested)<=set(active(sent)))
                        worst = max(worst,6+len(sent)+len(requested)+len(final)+1)
                        count += 1
        self.assertEqual(count,1152)
        self.assertEqual(worst,21)

    def test_adaptive_requirements(self):
        from .policy import cautious
        for i in range(256):
            bits = tuple(bool(i&(1<<j)) for j in range(8))
            full = answers(bits)
            sent = SUBSETS[hand(bits)]
            refresh = {0,1,2,3,7,8}
            for with_permissions in (False,True):
                seen = []
                def ask(g):
                    seen.append(g)
                    return full[g]
                partial = cautious(ask,with_permissions)
                self.assertEqual(len(seen),len(set(seen)))
                self.assertEqual(set(seen),set(partial))
                predicted = plan(MODEL,partial)
                self.assertTrue(set(sent)<=set(predicted))
                self.assertEqual(bool(set(sent)&refresh),bool(set(predicted)&refresh))
                self.assertLessEqual(len(predicted)+len(seen)+1,12+int(with_permissions))
