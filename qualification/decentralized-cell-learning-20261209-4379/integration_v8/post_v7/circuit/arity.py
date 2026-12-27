"""Adaptive verification of a binary vector. No gradients or model calls."""
from itertools import product
from collections import Counter
from pathlib import Path
import json

def design(p,k):
    assert 1<=k<=p
    r=k.bit_length()
    q=r+max(0,(p-((1<<r)-r-1)+k-1)//k)
    assert (1<<q)>=p+q+1
    assert sum(min(k,(1<<i)-1) for i in range(q-1))<p<=sum(min(k,(1<<i)-1) for i in range(q))
    schedule=[]
    left=p
    for i in reversed(range(q)):
        a=min(left,k,(1<<i)-1)
        if a:schedule.append(a)
        left-=a
    assert left==0
    return q,schedule

def obtain(p,k,ask):
    _,schedule=design(p,k)
    guess=[ask([(j,1)]) for j in range(p)]
    start=0
    for size in schedule:
        indices=list(range(start,start+size))
        start+=size
        if ask([(j,guess[j]) for j in indices]):continue
        # Exactly one answer was false. None stands for the verification answer.
        options=indices+[None]
        while len(options)>1:
            n=len(options)//2
            subset=options[:n]
            assert None not in subset
            if ask([(j,guess[j]) for j in subset]):options=options[n:]
            else:options=subset
        if options[0] is not None: guess[options[0]]^=1
        break
    return tuple(guess)

def validate(p,k):
    q,schedule=design(p,k)
    length=p+q
    hist=Counter()
    for x in product((0,1),repeat=p):
        for flip in range(-1,length):
            calls=0
            def oracle(rows):
                nonlocal calls
                assert 1<=len(rows)<=k and len({j for j,b in rows})==len(rows)
                v=int(all(x[j]==b for j,b in rows)) ^ int(flip==calls)
                calls+=1
                return v
            recovered=obtain(p,k,oracle)
            assert recovered==x and calls<=length
            # If this error was scheduled beyond termination, count truthful path only once.
            if flip<calls:hist[calls]+=1
    assert max(hist)==length
    assert sum(hist.values())==(1<<p)*(1+p+len(schedule))
    return dict(p=p,k=k,nonadaptive=3*p,adaptive=length,additional=q,
               groups=schedule,actual_length=dict(hist),paths=sum(hist.values()))
if __name__=='__main__':
    rows=[validate(p,k) for p in range(1,10) for k in range(1,p+1)]
    for row in json.loads(Path(__file__).with_name('SCALE.json').read_text()):
        p=row['p'];k=min(p,2)
        assert row['adaptive_search'][-1]==[p+design(p,k)[0],True]
    wide=[dict(p=p,k=k,worst=p+design(p,k)[0]) for p in (16,64,256,1024) for k in sorted({1,2,3,4,8,16,p})]
    res={'exhaustive':rows,'formula_only':wide,'paths':sum(r['paths'] for r in rows)}
    Path(__file__).with_name('ARITY.json').write_text(json.dumps(res,indent=1)+'\n')
    print(res['paths'],[(r['p'],r['k'],r['adaptive'],r['groups']) for r in rows if r['p']==7])
