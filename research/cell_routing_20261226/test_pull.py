"""Validate state, causality and all small complete matchings without a solver."""
from collections import Counter
from itertools import combinations_with_replacement,product
import json
import unittest

from pull_protocol import (HERE,canonical,run,source,DIST,WIDTHS,maximum,plan,arrive,
                           experiment,summarize)


def match(nodes):
    if not nodes:
        yield ()
        return
    for i in range(1,len(nodes)):
        for rest in match(nodes[1:i]+nodes[i+1:]):
            yield ((nodes[0],nodes[i]),*rest)


def transfer(x,edges):
    y = list(x)
    for a,b in edges:
        y[a] = y[b] = x[a]|x[b]
    return tuple(y)


class Pull(unittest.TestCase):
    def test_optimum(self):
        comparisons = 0
        for n in (2,4,6,8,10):
            candidates = list(match(tuple(range(n))))
            for x in combinations_with_replacement(range(4),n):
                seen = maximum(x)
                self.assertEqual(sorted(i for ab in seen for i in ab),list(range(n)))
                reached = sum(v.bit_count() for v in transfer(x,seen))
                expected = max(sum(v.bit_count() for v in transfer(x,m)) for m in candidates)
                self.assertEqual(reached,expected)
                comparisons += len(candidates)
        self.assertEqual(comparisons,10+35*3+84*15+165*105+286*945)

    def test_counterexample(self):
        x = (0,0,1,3)
        options = [transfer(x,m) for m in match((0,1,2,3))]
        acquired = [sum(v.bit_count() for v in y) for y in options]
        self.assertEqual(max(acquired),6)
        self.assertTrue(all(not y[2]&2 for k,y in zip(acquired,options) if k==max(acquired)))
        self.assertTrue(any(y[2]&2 for y in options))

    def test_early_causal(self):
        for a,b,u,v in product(range(4),repeat=4):
            if a&~u or b&~v:
                continue
            for t in ("ask","early","push"):
                state = [u,v]
                cache = [[0,0],[0,0]]
                stats = Counter()
                out = plan(t,0,[a,b],state,cache,{},stats)
                self.assertEqual(state,[u,v])
                if t=="early":
                    self.assertEqual(stats["asks"],25*((a!=3)+(b!=3)))
                if t=="ask":
                    self.assertEqual(stats["asks"],25*((u!=3)+(v!=3)))
                arrive(out,state,cache,stats)
                self.assertEqual(state,[u|v,u|v])
                if t=="ask":
                    self.assertEqual(stats["duplicate"],0)

    def test_expiration(self):
        # Only one novel record on the last task of one participant.
        b = bytearray(([0,0]+[1,0,0]*12)*512)
        b[508*38+2] = 2
        fixture = (bytes(b),[[0,0,0,0]]*12)
        late = experiment(fixture,"stream",0,4,"lag")
        early = experiment(fixture,"stream",0,4,"ask")
        self.assertEqual((late[12],late[13],late[16]),(1,0,1))
        self.assertEqual((early[12],early[13],early[16]),(1,1,0))
        self.assertEqual(early[6],late[6])
        self.assertNotEqual(early[-1],late[-1])

    def test_replay(self):
        for fresh in (False,True):
            for mode in DIST:
                obj = run(fresh,mode)
                name = "pull_"+("new" if fresh else "old")+"_"+mode+".json"
                self.assertEqual(canonical(obj)+b"\n",(HERE/name).read_bytes())
                summary = summarize(obj)
                for n in WIDTHS:
                    for key in ("cached","ask","early","push","directory","lag","code","askcode"):
                        s = summary[str(n)+"_"+key]
                        self.assertEqual(s["success"]+s["questions"],4096)
                        self.assertEqual(s["bytes"],sum(s[k] for k in ("data","asks","ack","registry","bootstrap")))
                    if n==1:
                        self.assertEqual(sum(v["bytes"] for k,v in summary.items() if k.startswith("1_")),0)
