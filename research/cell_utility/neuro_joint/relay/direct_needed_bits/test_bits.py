import unittest
from fractions import Fraction as F
from itertools import product
from ..direct_queue.test_queue import mock
from ..direct_queue.replay import calendar,ZERO
from ..direct_repeated.study import ranking
from .certificate import forced,smallest,pivotal
from .replay import choose,audit


def reference(prior,items,truth):
    s,n = list(prior),[1]*3
    for (seq,i,w),z in zip(items,truth,strict=True):
        n[i] += w
        s[i] += z*w
    return ranking([a/b for a,b in zip(s,n,strict=True)])[0]


class Certificates(unittest.TestCase):
    def test_small(self):
        for prior in ((F(1,2),)*3,(F(1,2),F(1,3),F(2,3))):
            for weights in product((1,2),repeat=4):
                items = [(j,i,w) for j,(i,w) in enumerate(zip((0,1,2,0),weights,strict=True))]
                score = {z:reference(prior,items,z) for z in product((0,1),repeat=4)}
                masks = {}
                for flags in product((-1,0,1),repeat=4):
                    known = {j:z for j,z in enumerate(flags) if z!=-1}
                    choices = {v for actual,v in score.items() if all(actual[j]==z for j,z in known.items())}
                    target = next(iter(choices)) if len(choices)==1 else None
                    self.assertEqual(forced(prior,items,known,1,2),target)
                    self.assertEqual(forced(prior,items,known,0,2),2)
                    if target is not None:
                        masks[flags] = target
                for z,v in score.items():
                    minimum = min(4-flags.count(-1) for flags in masks
                                  if all(a in (-1,b) for a,b in zip(flags,z)))
                    values = dict(enumerate(z))
                    self.assertEqual(minimum,smallest(prior,items,values,1,2))
                    relevant = {i for i in range(4) if score[z[:i]+(1-z[i],)+z[i+1:]]!=v}
                    self.assertEqual(relevant,pivotal(prior,items,values,1,2))

    def test_budget(self):
        data = mock([(0,30),(1,20),(2,15),(3,4)],(0,1,1,0))
        data["b"] = mock([(1,30),(1,20),(3,20),(7,7)],(1,1,0,0))["a"]
        dates = calendar(data,ZERO)
        rates = (F(1,3),F(3,4),F(1,4))
        snapshot,paths = choose(data,dates,rates,2)
        for _,trace in paths.items():
            self.assertEqual([v[2] for v in trace[0]],[1]*5+[2]*3)
            self.assertEqual(len(trace[2]),0)
            self.assertEqual(audit(data,rates,2,trace)["max_certificate"],0)
        for profile in snapshot["profiles"].values():
            self.assertEqual(profile["counts"]["subscribe_until"],4)


if __name__=="__main__":
    unittest.main()
