"""Recompute after every write, including malformed and self-contradictory histories."""
from itertools import product,permutations
from collections import Counter
import random,json
from forest import Forest,OK,code,unpack
from model import Packed,Static,Field,direct,compile_field,need,SIZE,N


def prefixes(edges,n):
    a,b,t=Field(),Packed(),Forest()
    moved=0
    for j,e in enumerate(edges,1):
        c,m=b.add(e)
        need(a.add(e)==c==t.add(e))
        t.check()
        b.check()
        moved+=m
        s=Static(edges[:j])
        for u,v in product(range(n),repeat=2):
            ref=a.offset(u,v)
            need(ref==b.offset(u,v)==s.offset(u,v)==t.offset(u,v))
            if n<=3:need(direct(edges[:j],(u,v))==ref)
    need(moved<=n*(n.bit_length()-1))
    return moved


def main():
    for n in range(OK):need(code(*unpack(n))==n)
    panels=steps=0
    pairs=((0,1),(1,2),(2,0))
    choices=[None,*product((-1,0,1),repeat=2)]
    for t in product(choices,repeat=3):
        edges=[(*e,*v) for e,v in zip(pairs,t,strict=True) if v is not None]
        for order in permutations(edges):
            prefixes(order,3)
            panels+=1
            steps+=len(order)
    rng=random.Random(5319)
    counts=Counter()
    cases=[]
    for _ in range(24):
        e=[(rng.randrange(N),rng.randrange(N),rng.randrange(-1,2),rng.randrange(-1,2)) for j in range(45)]
        cases.append(e)
    cases.append([(i,i-1,1,-1) for i in range(1,N)])
    cases.append([(i,i+k,1,1) for k in (1,2,4,8,16) for i in range(0,N,2*k) if i+k<N])
    for edges in cases:counts[prefixes(edges,N)]+=1
    # A duplicate measurement is redundant now. After retracting the first it matters.
    p=(0,1,1,-1)
    first,second=Packed(),Packed()
    first.add(p)
    second.add(p)
    second.add(p)
    need(first.image()==second.image())
    need(Packed().offset(0,1)=='disconnected' and first.offset(0,1)==(1,-1))
    errors=0
    for e in ((1,2,-2,1),(-1,2,1,1),(1,26,0,1),(0,1,0,True),[3,1,0,0]):
        try:first.add(e)
        except ValueError:errors+=1
    need(first.image()==second.image() and errors==5)
    return dict(payload=SIZE,forest=N,unit_codes=OK,orderings=panels,prefixes=steps,small_reads=steps*9,
        wide_streams=len(cases),wide_reads=sum(map(len,cases))*N*N,moves=dict(counts),
        deletion_not_identifiable=True,rejected=errors)


if __name__=='__main__':print(json.dumps(main(),sort_keys=True,indent=1))
