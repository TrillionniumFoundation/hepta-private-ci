from fractions import Fraction as F
from itertools import product
import unittest
from ..direct_queue.replay import calendar,ZERO
from ..direct_queue.test_queue import mock
from ..direct_tick_fold.codec import size
from ..direct_repeated.study import ranking,IDS
from .game import responses,Game
from .play import play


def literal(state,prev,tick):
    base,mass,s,d = state
    classes = (1,)*s+(2,)*d
    entries = []
    for z in product((-1,0,1),repeat=len(classes)):
        known = [(w,bit) for w,bit in zip(classes,z) if bit!=-1]
        level = (base+sum(w*bit for w,bit in known))/(mass+sum(w for w,_ in known))
        entries.append((level,size(len(classes),len(known))))
    return entries


def exhaustive(states,prev,tick):
    completions = [literal(v,prev,tick) for v in states]
    entry = [1+int(tick-k>=70) for k in prev]
    variable = tuple(i for i in IDS if sum(states[i][2:]))
    def visit(rest,known,quota):
        attainable = set()
        for levels in product(*([known[i]] if i in known else [v for v,c in completions[i]] for i in IDS)):
            attainable.add(ranking(levels)[0])
        if len(attainable)==1:
            teacher = next(iter(attainable))
            return (1 if teacher in known else entry[teacher]),0
        if not quota:
            return None
        values = []
        for i in rest:
            outcomes = []
            for v,extra in completions[i]:
                r = visit(tuple(k for k in rest if k!=i),known|{i:v},quota-1)
                if r is None:
                    break
                outcomes.append((r[0]+entry[i]+1+extra,r[1]+1))
            else:
                values.append((max(x for x,y in outcomes),max(y for x,y in outcomes)))
        return min(values) if values else None
    return [v for m in range(4) if (v:=visit(variable,{},m)) is not None]


def examples():
    rows = []
    for numbers,ends,rewards in [
            ((16,24,26),(6,11,12,4,9,15,6,13),(1,1,1,0,1,0,1,0)),
            ((24,23,10),(1,11,4,9,9,7,8,13),(1,0,0,1,0,1,0,1))]:
        prior = tuple(F(q,32) for q in numbers)
        tasks = {i:mock([(j,ends[j]) for j in range(i,8,2)],rewards[i::2])["a"] for i in range(2)}
        dates = calendar(tasks,ZERO)
        anchor = ranking(prior)[0]
        pair = {}
        selected = set()
        for mode in ("mass","polls","bytes"):
            signature,result = play(tasks,dates,prior,anchor,True,0,mode)
            selected.add(signature["actions"])
            pair[mode] = (result["polls"],result["wire"])
        rows.append((pair,len(selected)))
    return rows


class Check(unittest.TestCase):
    def test_responses(self):
        for s,d in product(range(4),repeat=2):
            state = (F(2,3),1,s,d)
            costs = {}
            for level,b in literal(state,[0]*3,1):
                costs[level] = max(costs.get(level,0),b)
            self.assertEqual(dict(responses(*state)),costs)

    def test_games(self):
        for prior in ((F(1,2),)*3,(F(2,3),F(1,4),F(7,8))):
            for w in product((0,1,2),repeat=3):
                states = [(prior[i],1,int(v==1),int(v==2)) for i,v in enumerate(w)]
                prev,tick = [1,2,5],72
                pairs = exhaustive(states,prev,tick)
                for obj in ("polls","bytes"):
                    exact = min(pairs,key=lambda x:x[::-1] if obj=="polls" else x)
                    self.assertEqual(Game(states,prev,tick,obj).begin()[0][:2],exact)

    def test_counterexamples(self):
        for case,(row,n) in enumerate(examples()):
            self.assertEqual(n,1)
            self.assertEqual(row["mass"]>row["polls"],case==0)
            self.assertNotEqual(row["mass"],row["polls"])
        state = [(F(1,8),1,1,0),(F(7,8),1,0,0),(F(7,8),1,1,0)]
        self.assertEqual(Game(state,[0]*3,1,"mass").begin()[0][:2],(7,2))
        self.assertEqual(Game(state,[0]*3,1,"polls").begin()[0][:2],(4,1))


if __name__=="__main__":
    unittest.main()
