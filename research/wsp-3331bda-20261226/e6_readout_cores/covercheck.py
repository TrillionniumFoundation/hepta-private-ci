"""Audit that every pair or triple lies inside a proved jointly feasible set."""
from access import *

def members(m):
    while m:
        t=m&-m
        yield t.bit_length()-1
        m^=t

def count(bits,n,k):
    full=(1<<n)-1
    if k==2:
        co=[0]*n
        for mask in bits:
            assert 0<mask<=full
            for i in members(mask):
                co[i]|=mask
        return sum(((full^co[i])>>(i+1)).bit_count() for i in range(n))
    assert k==3
    co=[[0]*n for _ in range(n)]
    for mask in bits:
        assert 0<mask<=full
        for i,j in combinations(members(mask),2):
            co[i][j]|=mask
    return sum(((full^co[i][j])>>(j+1)).bit_count() for i,j in combinations(range(n),2))

def old():
    d=read('frontier.json')
    masks=list(map(int,d['full']['masks']))
    return [sum(1<<i for i,x in enumerate(masks) if x>>j&1) for j in range(len(d['order']))]
