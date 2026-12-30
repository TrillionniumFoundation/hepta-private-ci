"""Fault injection on the HIA public buffer API, no host side effects."""
from random import Random
from solver import encode,independent
from native import ensure,TAG,LIMIT
def tests(k,old):
    rng=Random(592044)
    cases=0
    def check(m,a,ab):
        nonlocal cases
        got=k.choose(m,a,ab)
        ensure(got==independent(m,a,ab))
        cases+=1
    check(0,0,[0]*30)
    check(0,TAG,[TAG]*30)
    check(1<<19,0,[TAG,encode(16,352,LIMIT-(1<<19)-1)]+[0]*28)
    for _ in range(2048):
        choices=[]
        for i in range(30):
            n=rng.randrange(177)
            c=rng.randrange(min(8,n)+1)
            choices.append(encode(c,n,rng.randrange(1<<22)) if rng.randrange(4) else 0)
        check(rng.randrange(1<<20),rng.choice((TAG,0)),choices)
    failures=[]
    def invalid(name,args,n,expected=1):
        status,out=k.invoke(name,args,n)
        ensure(status==expected and out==None)
        failures.append(status)
    inp=[0,TAG,TAG]+[0]*30
    for i,bad in ((0,1<<20),(1,1),(1,encode(0,0,0)+(1<<26)),(1,TAG+(1<<42)),(2,0),(8,(1<<64)-1)):
        z=inp.copy()
        z[i]=bad
        invalid('choose',z,5)
    for a,b in [(encode(16,16,0),encode(1,1,0)),(encode(0,352,0),encode(0,1,0)),(encode(0,0,LIMIT-1),encode(0,0,1))]:
        invalid('choose',inp[:3]+[a,b]+[0]*28,5)
    invalid('choose',inp[:-1],5)
    invalid('choose',inp,4)
    for bit in range(2048):
        altered=old[:]
        altered[bit//16]^=1<<(bit%16)
        r=k.rewrite(altered,altered,old,1,True)
        ensure(r==dict(fee=1,changed=1,weights=old,restore=altered))
    patch=[0,2048]+old+old+[0]*128
    for i,bad in ((0,2),(1,2049),(2,1<<16),(257,old[-1]^1),(258,(1<<20)+15),
                  (258,(2<<20)+33),(385,1),(385,(1<<64)-1)):
        z=patch.copy()
        z[i]=bad
        invalid('rewrite',z,258)
    invalid('rewrite',patch[:-1],258)
    invalid('rewrite',patch,257)
    invalid('rewrite',[0,0]+patch[2:],258,2)
    return dict(random_and_extreme=cases,bit_fees=2048,rejected=failures)
