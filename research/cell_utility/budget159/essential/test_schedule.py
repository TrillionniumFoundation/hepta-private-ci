from fractions import Fraction as F
from itertools import product
from unittest import TestCase

from .schedule import reduce,plan,fee,materialize,compare


def programs(pub,t,broken,pending=False):
    # Exhaust all feasible ordered programs with a two-outcome terminal decision set.
    yield 4,()
    yield 5,()
    if t==6:
        return
    def nexts(a,b):
        if pending or (a==2 and pub["read_delay"][t]==1):
            bad = list(programs(pub,t+1,True))
            ok = list(programs(pub,t+1,False))
            yield from product(bad,ok,ok)
        else:
            yield from ((x,) for x in programs(pub,t+1,b,a==2))
    for a in (1,2,3):
        if (a==2 and (pending or broken or t+pub["read_delay"][t]>6)) or (a==3 and not broken):
            continue
        for children in nexts(a,False if a==3 else broken):
            yield a,children


def cost(pub,t,tree,outcomes):
    a,children = tree
    if not children:
        return a,t,F(),0
    v = children[0] if len(children)==1 else children[outcomes[t-4]]
    ans,n,price,reads = cost(pub,t+1,v,outcomes)
    return ans,n,price+fee(pub,a,t),reads+int(a==2)


class Scheduling(TestCase):
    def test_every_program(self):
        for first,second,broken in product((1,2),(1,2),(True,False)):
            p = dict(read_delay=[1]*4+[first,second],read_price=[0]*4+[.125,.0625],
                     repair_price=.05,latency_price=.01,duration=[1]*6)
            canonical = {}
            for old in programs(p,4,broken):
                graph = reduce(old,4)
                new = plan(p,graph,4,broken)
                self.assertEqual(reduce(new,4),graph)
                labels = []
                for outcomes in product(range(3),repeat=2):
                    a,u,x,n = cost(p,4,old,outcomes)
                    b,v,y,m = cost(p,4,new,outcomes)
                    self.assertTrue(a==b and v<=u and y<=x and m<=n)
                    labels.append(a)
                self.assertEqual(canonical.setdefault(tuple(labels),graph),graph)

    def test_late_read(self):
        p = dict(read_delay=[1,1,1,1,2,1],read_price=[.5]*5+[.1])
        graph = (6,((4,()),(5,()),(0,())))
        self.assertEqual(plan(p,graph,4),(1,((2,graph[1]),)))
        self.assertEqual(plan(p,graph,4,True),(3,((2,graph[1]),)))
        with self.assertRaises(ValueError):
            plan(p,graph,5,True)

    def test_partitions(self):
        old = [(((1,j),),(4,5,3,4,1)) for j in range(3)]
        new = [((),(4,1,0,0,0))]
        r = compare(old,new)
        a,b = materialize(old),materialize(new)
        self.assertEqual(r["earlier"],sum(x[1]>y[1] for x,y in zip(a,b,strict=True)))
        self.assertEqual(r["fewer"],729)
        with self.assertRaises(ValueError):
            compare(old,[((),(5,1,0,0,0))])
