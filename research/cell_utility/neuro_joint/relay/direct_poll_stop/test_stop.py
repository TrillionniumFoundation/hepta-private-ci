import unittest
from fractions import Fraction as F
from itertools import product
from random import Random
from ..direct_queue.test_queue import mock
from ..direct_queue.replay import calendar,ZERO
from ..direct_lag_range.sweep import clocks
from ..direct_tick_fold.codec import pack
from ..direct_tick_skip.code import encode,POLL,REPORT,PLAIN
from ..direct_repeated.study import bit,ranking
from .policy import one,fits,reserve,Trace,ANCHOR,OPTIONS,BUDGETS


def literal(tasks,times,prior,lag,mode,k,budget):
    queue = [[],[],[]]
    index = [-1]*3
    n = len(times)
    weight = [1]*3
    value = list(prior)
    paid = rounds = used = accepted = 0
    active = k!=0
    if not active:
        return (0,0,0,0,"never"),(ANCHOR,)*n
    path = []
    for j,(now,key,trial,end) in enumerate(times):
        if not active:
            path.append(ANCHOR)
            continue
        if budget=="guard" and not fits(paid,rounds,tuple(map(len,queue))):
            active = False
            why = "guard"
            path.append(ANCHOR)
            continue
        asked = set()
        while True:
            count = [0 if i in asked else len(queue[i]) for i in range(3)]
            lo = [v/(m+s) for v,m,s in zip(value,weight,count,strict=True)]
            hi = [(v+s)/(m+s) for v,m,s in zip(value,weight,count,strict=True)]
            chosen = ranking(lo)[0]
            if all(i==chosen or (lo[chosen],-chosen)>(hi[i],-i) for i in range(3)):
                break
            i = next(a for a in ranking(hi) if count[a])
            asked.add(i)
            slots = [(h,bit(tasks[times[s][1]][i][times[s][2]])) for h,s in enumerate(queue[i])
                     if lag is not None and times[s][3][i]+lag<=now]
            paid += len(encode(index[i],j,POLL))+len(pack(len(queue[i]),slots,True))
            index[i] = j
            rounds += 1
            for h,z in reversed(slots):
                queue[i].pop(h)
                value[i] += z
                weight[i] += 1
        diff = 2*(value[ANCHOR]-prior[ANCHOR])-(weight[ANCHOR]-1)
        if (mode=="arrived" and weight[ANCHOR]-1>=k or
            mode=="signed" and (diff>=k if k>0 else diff<=k)):
            active = False
            why = "reply"
            path.append(ANCHOR)
            continue
        used += int(chosen!=ANCHOR)
        accepted += 1
        path.append(chosen)
        if used==5 or accepted==n:
            active = False
            why = "end"
        elif mode=="fixed" and accepted==k:
            active = False
            why = "fixed"
        if active:
            queue[chosen].append(j)
        if len(encode(index[chosen],j,REPORT if active else PLAIN))!=1:
            raise ValueError("assignment escape")
        index[chosen] = j
    for i,waiting in enumerate(queue):
        if waiting:
            slots = [] if lag is None else [(h,bit(tasks[times[s][1]][i][times[s][2]]))
                                             for h,s in enumerate(waiting)]
            paid += 1+len(pack(len(waiting),slots,True))
    return (accepted,paid,rounds,used,why),tuple(path)


class Verify(unittest.TestCase):
    def test_guard(self):
        for n in range(1,69):
            possible = [1+len(pack(n,[(i,0) for i in range(k)],True)) for k in range(n+1)]
            self.assertEqual(max(possible),reserve(n))
            self.assertGreaterEqual(reserve(n),reserve(n-1))
        self.assertTrue(fits(211,95,[0,0,1]))
        self.assertFalse(fits(212,95,[0,0,1]))
        self.assertFalse(fits(211,96,[0,0,1]))

    def test_episodes(self):
        rates = (F(1,4),F(1,2),F(3,5))
        rng = Random(20261225)
        cases = 0
        for n in (2,17):
            tasks = {i:mock([(j,rng.randrange(j,j+8)) for j in range(i,n*4,n)],
                            [rng.randrange(2) for j in range(4)])["a"] for i in range(n)}
            times = clocks(calendar(tasks,ZERO))
            for lag in (0,4000000,None):
                t = one(tasks,times,rates,lag)
                for mode,keys in OPTIONS.items():
                    for budget,k in product(BUDGETS,keys if n==2 else keys[:6]+keys[-3:]):
                        actual = t.choose(budget,mode,k)
                        guide = literal(tasks,times,rates,lag,mode,k,budget)
                        self.assertEqual((actual,t.route(actual[0])),guide)
                        cases += 1
        self.assertGreater(cases,1300)

    def test_permanent(self):
        tasks = mock([(0,1),(2,3),(3,3),(4,4)],(1,0,0,1))
        t = one({},clocks(calendar(tasks,ZERO)),(F(1,2),F(1,2),F(3,5)),None)
        self.assertEqual(t.choose("guard","arrived",1),t.choose("guard","fixed",68))
        self.assertEqual(t.choose("guard","fixed",1),(1,0,0,0,"fixed"))


if __name__=="__main__":
    unittest.main()
