"""Pure finite countermodels. Compare an exact image to all reachable tables."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from itertools import product,permutations
from collections import Counter
from mq_orbit import image,OPEN,check
import mq_orbit_single as kernel

V=tuple(range(4))

def brute(D,E,task):
    # Enumerate every reachable partial completion by branching at a new key.
    # Every traversal has a full extension. Unread keys cannot affect the trace.
    records={m:set() for m in ('free','cover','ordered')}
    x,path=task
    calls=0
    def step(j,x,seen,filled):
        nonlocal calls
        if j==len(path):
            calls+=1
            records['free'].add(x)
            if len(seen)==len(E) and set(seen)==set(E):records['cover'].add(x)
            if seen==tuple(E):records['ordered'].add(x)
            return
        k=x,path[j]
        if k in E:step(j+1,E[k],seen+(k,),filled)
        elif k in D:step(j+1,D[k],seen,filled)
        elif k in filled:step(j+1,filled[k],seen,filled)
        else:
            for y in V:
                filled[k]=y
                step(j+1,y,seen,filled)
            del filled[k]
    step(0,x,(),{})
    return records,calls

def tables():
    keys=((0,'q'),(1,'p'),(1,'q'))
    return [{k:x for k,x in zip(keys,v) if x is not None}
            for v in product((None,0,1),repeat=3)]

def run():
    # D and E contain only core subjects and objects 0,1. States 2 and 3 are fresh.
    # (0,p) is the first missing edge, after an optional consumed child prefix.
    checked=Counter()
    tails=[s for n in range(3) for s in product(('p','q','h'),repeat=n)]
    for D in tables():
        for edit in tables():
            for perm in permutations(edit):
                for head in (False,True):
                    E={(1,'h'):0} if head else {}
                    E.update((k,edit[k]) for k in perm)
                    for t in tails:
                        task=(1,('h','p')+t) if head else (0,('p',)+t)
                        records,calls=brute(D,E,task)
                        checked['problems']+=1;checked['reachable_assignment_leaves']+=calls
                        for mode,expected in records.items():
                            calculated=image(D,E,task,mode)
                            got=kernel.image(D,E,task,mode)
                            a=set(V) if calculated is OPEN else set(calculated)
                            b=set(V) if got is kernel.OPEN else set(got)
                            check(a==b==expected,'symbolic mismatch')
                            checked['images']+=1
                            checked[mode+'_size_'+str(len(a))]+=1
                        # An arbitrary renaming may reorder every edit in the input.
                        rho={0:7,1:2,2:23,3:20}
                        def rename(d):
                            return {(rho[x],r):rho[v] for (x,r),v in reversed(tuple(d.items()))}
                        r=kernel.image(rename(D),rename(E),(rho[task[0]],task[1]))
                        expected={rho[x] for x in records['cover']}
                        check((set(rho.values()) if r is kernel.OPEN else set(r))==expected,'symmetry')
                        checked['renamed_and_reversed']+=1
    # The same observation can fail the contract. The prior task is (h,p,q).
    # Child declares h(0)=1 and q(2)=3, but p(1) could instead target 4.
    e={(0,'h'):1,(2,'q'):3}
    d={(0,'h'):5,(5,'p'):2,(2,'q'):6,(4,'q'):7}
    q=(0,('h','p','q'))
    check(kernel.image(d,e,q,'cover')=={3},'conditional')
    check(kernel.image(d,e,q,'free') is kernel.OPEN,'unconditional')
    check(kernel.image({**d,(1,'p'):4},e,q,'free')=={7},'violated')
    # Conditional results for different questions need not share a completion.
    left={(0,'h'):1,(2,'q'):3}
    right={(0,'h'):1,(4,'q'):7}
    no_extra={(0,'h'):5,(5,'p'):2,(2,'q'):6}
    check(kernel.image(no_extra,left,q)=={3} and kernel.image(no_extra,right,q)=={7},'local')
    check(not any(kernel.image({**no_extra,(1,'p'):x},left,q) and
                  kernel.image({**no_extra,(1,'p'):x},right,q) for x in range(8)),'global')
    return dict(counts=dict(checked),failure=dict(contract_false=True,no_joint_completion=True))

if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,separators=(',',':')))
