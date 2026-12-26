from itertools import permutations,product
from random import Random
from unittest import TestCase

from .classes import OBJECTIVES,solve


def brute(data):
    keys = sorted({k for _,names,*_ in data for k in names if k is not None})
    values = {k:0 for k in OBJECTIVES}
    for flags in product((0,1),repeat=len(keys)):
        policy = dict(zip(keys,flags,strict=True))
        allowed = True
        lower = upper = 0
        for w,names,a,b,y,z in data:
            indices = [i for i,k in enumerate(names) if policy.get(k,0)]
            cost = sum(10*y[i]+1 for i in indices)
            options = []
            for p in permutations(range(4)):
                matched = [i for i in indices if a[i] is not None and a[i]==b[p[i]]]
                score = 10*sum(z[p[i]] for i in matched)-cost
                options.append((len(matched),score,score+10*(len(indices)-len(matched))))
            count = max(q[0] for q in options)
            allowed &= count==len(indices)
            lower += w*min(v for n,v,_ in options if n==count)
            upper += w*max(v for n,_,v in options if n==count)
        for rule in (("partial","strict") if allowed else ("partial",)):
            values[rule+"_low"] = max(values[rule+"_low"],lower)
            values[rule+"_high"] = max(values[rule+"_high"],upper)
    return values


class Tests(TestCase):
    def test_small_archives(self):
        rng = Random(144)
        for _ in range(60):
            dataset = []
            for j in range(3):
                a,b = [[rng.randrange(7) for i in range(4)] for _ in range(2)]
                keys = [x%4 for x in a]
                y,z = [[rng.randrange(2) for i in range(4)] for _ in range(2)]
                dataset.append((j+1,keys,a,b,y,z))
            exact = brute(dataset)
            entries = solve(dataset,{0,2})[0]["results"]
            self.assertEqual(exact,{k:entries[k]["units"] for k in OBJECTIVES})

    def test_capacity_blocks_other_tasks(self):
        dataset = [(1,[1]*4,[1]*4,[1]*4,[0]*4,[1]*4),
                   (1,[1]*4,[1]*4,[1,1,1,2],[0]*4,[1]*4)]
        checked = solve(dataset,{1})[0]
        self.assertEqual(checked["summary"]["eligible_rows"],0)
        self.assertEqual(checked["results"]["strict_low"]["units"],0)
        self.assertEqual(checked["results"]["partial_low"]["units"],62)
        self.assertEqual(checked["results"]["partial_high"]["units"],72)
        self.assertFalse(checked["results"]["trained"]["admissible"])

    def test_missing(self):
        items = [(1,[1,1,None,None],[0,0,None,None],[0,0,0,None],[0]*4,[0,1,1,1])]
        report = solve(items,{1})[0]
        self.assertEqual(report["summary"]["available"],2)
        self.assertEqual(report["summary"]["complete"],0)
        self.assertEqual(report["results"]["strict_low"]["units"],8)
        self.assertEqual(report["results"]["strict_high"]["units"],18)

    def test_information_restriction(self):
        with self.assertRaises(ValueError):
            solve([(1,[1,1,1,0],[1]*4,[1]*4,[1]*4,[0]*4)])
