"""Test the subset optimization independently, including skewed starting positions."""
from itertools import product
import sys

from frontier import Pool,limits,minimum,DOMAINS,fit,collect
from actors import controller


def check(root):
    for d in DOMAINS:
        w = Pool(root,d)
        tables,_,_ = limits(w)
        walk = controller(w)
        for j in range(8):
            trace = walk(j,'active',24)
            assert fit(collect(trace[:12]))==w.target
            for key,s,t in trace:
                menu = w.menu(j,s)
                assert list(w.legal(j,s))==[k for k,_,_ in menu]
                assert (key,s,t) in menu
        cases = [(j,)*4 for j in range(8)]+[(0,1,2,3),(4,5,6,7),(6,6,7,0),(2,0,2,7)]
        for ids in cases:
            schedules = []
            for choices in product(*(tables[j].items() for j in ids)):
                (a,b,c,e),lengths = zip(*choices,strict=True)
                if a|b|c|e==w.full:
                    schedules.append((lengths,sum(lengths)))
            for t in range(1,7):
                budget = min((b for ns,b in schedules if max(ns)<=t),default=None)
                assert budget==minimum(tables,ids,[t]*4,w.full)
    for n,expected in [(16,(5,6)),(24,(7,9))]:
        choices = [a for a in product(range(1,n),repeat=4) if sum(a)==n]
        asynchronous = min(max(max(x[:3]),2*x[3]) for x in choices)
        barrier = min(max(x)+x[3] for x in choices)
        assert (asynchronous,barrier)==expected


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    check(sys.argv[1])
    print('ok')
