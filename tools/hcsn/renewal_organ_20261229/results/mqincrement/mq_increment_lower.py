"""Disjunctive lower bounds from incompatible simultaneous local optima."""
from mq_increment_propagate import *
from collections import Counter
from itertools import combinations
def refute(a,pools,allowed):
    active=[t for t in pools if t[0]<0 or t[0] in allowed]
    return close(a,active)[0]

def shrink(a,pools,core):
    current=core
    for j in sorted(core):
        if j in current:
            smaller=refute(a,pools,current-{j})
            if smaller is not None:current=smaller
    b.check(refute(a,pools,current) is not None,'invalid contradiction')
    return tuple(sorted(current))

def conflicts(f,k,cap):
    pools=conditions(f,k)
    variables={j for j,_,_ in pools if j>=0}
    cuts=[]
    seen=set()
    viable=[]
    def visit(relaxed):
        q=frozenset(relaxed)
        if q in seen:return
        seen.add(q)
        conflict=next((C for C in cuts if not q.intersection(C)),None)
        if conflict is None:
            core=refute(f.G,pools,variables-q)
            if core is None:viable.append(tuple(sorted(q)));return
            conflict=shrink(f.G,pools,core)
            cuts.append(conflict)
        if len(q)<cap:
            for j in conflict:visit(q|{j})
    visit(set())
    return cuts,viable,len(seen)
