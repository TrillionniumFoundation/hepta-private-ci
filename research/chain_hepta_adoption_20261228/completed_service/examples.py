"""Finite reference enumeration for completion times. Only synthetic dated observations."""
import itertools
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from accounting import Scope,Binding,Observation,EVENTS,Evidence
from fractions import Fraction
import json


def ok(x,label):
    if not x:
        raise ValueError(label)


def main():
    request=Scope('example','sample')
    another=Scope('example','next')
    a=Binding(request,'r0','v','c')
    b=Binding(request,'r1','v','c')
    c=Binding(another,'r2','v','d')
    mark={name:12 for name in EVENTS}
    full=orderings=splits=mixed=0
    # Independent method: scan ticks until all four labels have been seen.
    for ts in itertools.product([None,0,1,2,3],repeat=4):
        rows=[Observation(a,k,t)for k,t in zip(EVENTS,ts)if t is not None]
        at=None
        for tick in range(4):
            if all(any(e.time<=tick and e.event==k for e in rows)for k in EVENTS):
                at=tick
                break
        expected={} if at is None else {request:at}
        ref=Evidence(frozenset(rows))
        ok(ref.timely(4)==expected,'clock enumeration')
        ok(ref.window(0,4,{}) is None,'unavailable')
        ok(ref.window(0,4,dict(mark,confirmed=2)) is None,'not yet sealed')
        for i in range(5):
            def count(u,v):
                if u==v:return 0
                keys,rate=ref.window(u,v,mark)
                ok(rate==Fraction(len(keys)*10**9,v-u),'rate')
                return len(keys)
            ok(count(0,i)+count(i,4)==len(expected),'adjacent')
            splits+=1
        for order in itertools.permutations(rows):
            evidence=Evidence()
            for e in order:
                one=Evidence(frozenset([e]))
                evidence=one.combine(evidence).combine(one)
            ok(evidence==ref and evidence.timely(4)==expected,'observation order')
            orderings+=1
        full+=1
    # Two possible bindings under a scope plus one independent scope.
    # Encode all subsets independently for all three, then compare with the
    # direct criterion on each binding using integer masks.
    def contribution(key,pattern,base):
        return Evidence(frozenset(Observation(key,k,base+j) for j,k in enumerate(EVENTS)
                                  if pattern & (1<<j)))
    for u,v,w in itertools.product(range(16),repeat=3):
        x,y,z=contribution(a,u,1),contribution(b,v,2),contribution(c,w,5)
        expected={}
        if u==15 or v==15:
            expected[request]=4 if u==15 else 5
        if w==15:
            expected[another]=8
        left=x.combine(y).combine(z)
        right=z.combine(y.combine(x)).combine(y)
        ok(left==right and left.timely(12)==expected,'join per binding')
        ok(dict(left.window(0,12,mark)[0])==expected,'two requests')
        mixed+=1
    return dict(single=full,observation_orders=orderings,window_partitions=splits,
                scope_masks=mixed,measured_production_rate=None)


if __name__=='__main__':
    print(json.dumps(main(),sort_keys=True,indent=1))
