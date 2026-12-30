"""Standalone exhaustive and adversarial tests. No model/data inputs."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from command_capacity import solve
from itertools import product
from random import Random
from hashlib import sha256
from collections import Counter
import json

def check(v,why):
    if not v:raise AssertionError(why)

def top(s):
    return sorted(range(len(s)),key=lambda i:(-s[i],i))

def verify(scores,b,x,S):
    s,j=scores
    a=[t+S*(u-v) for t,u,v in zip(s,x,b)]
    return a.index(max(a))==j

def brute(b,p,c,Q,S,cap,alloc):
    viable=[]
    for x in product(range(-Q,Q+1),repeat=len(b)):
        alloc['box_visited']+=1
        r=max(abs(u-v) for u,v in zip(x,b))
        if r>cap or not all(verify(row,b,x,S) for row in p):continue
        ids=frozenset(i for i,t in enumerate(c) if verify(t,b,x,S))
        viable.append((ids,r,x))
    check(viable,'base feasibility')
    individual=sorted(set().union(*(row[0] for row in viable)))
    opt=max(len(t[0]) for t in viable)
    alloc['viable']+=len(viable)
    ans=solve(b,p,c,Q,S,radius=cap)
    check(ans['lower']==ans['upper']==opt and ans['optimal'],'exact cardinality')
    check(ans['individual_ids']==individual,'singletons')
    chosen=set(ans['accepted'])
    check(chosen==set(i for i,row in enumerate(c) if verify(row,b,ans['bias'],S)),'witness')
    check(all(verify(row,b,ans['bias'],S) for row in p),'unchanged protection')
    rad,x=min((r,x) for ids,r,x in viable if chosen<=ids)
    check((ans['radius'],tuple(ans['bias']))==(rad,x),'least witness')
    check(all(all(k>=v for k,v in zip(xx,x)) for ids,r,xx in viable if chosen<=ids and r==rad),'coordinatewise')
    if len({c[i][1] for i in individual})<=1:
        check(opt==len(individual) and ans['nodes']==0,'shared target')
        alloc['one_target_feasible_sets']+=1
    for budget in (0,1):
        t=solve(b,p,c,Q,S,radius=cap,node_limit=budget)
        check(t['lower']<=opt<=t['upper']<=len(individual),'budget bracket')
        check(t['nodes']<=budget and t['optimal']==(t['upper']==t['lower']),'budget stop')
        alloc['partial_intervals']+=1
        alloc['partial_nonzero_width']+=int(not t['optimal'])
    alloc['max_nodes']=max(alloc['max_nodes'],ans['nodes'])
    alloc['strict_conflict']+=int(opt<len(individual))
    alloc['instances']+=1

def exhaustive():
    r=Random(91235407); alloc=Counter()
    for m in (2,3,4):
        for Q in (1,2):
            for S in (1,2,5):
                for rep in range(70):
                    b=tuple(r.randint(-Q,Q) for _ in range(m))
                    def scores():return [r.randint(-Q*S,Q*S) for _ in range(m)]
                    p=[];c=[]; anchor=r.randrange(m); runner=(anchor+1)%m
                    def frozen(a):
                        # Force chosen distinct top scores. Sorting ties still uses class IDs.
                        x=scores(); x[anchor]=Q*S+2
                        if a:x[runner]=Q*S+1
                        return x
                    for _ in range(r.randint(0,5)):
                        s=frozen(False) if rep%4<=1 else scores()
                        p.append((s,top(s)[0]))
                    for _ in range(r.randint(1,10)):
                        s=frozen(rep%4==0) if rep%4<=1 else scores()
                        j=r.randrange(m) if rep%4==3 else top(s)[1]
                        c.append((s,j))
                    if rep%3==0:c.extend(c[:2])
                    cap=r.randrange(2*Q+1) if rep%5==0 else 2*Q
                    brute(b,p,c,Q,S,cap,alloc)
    # Every subset of 8 two-score ties/gaps with both target choices.
    b=(0,0)
    u=[((a,0),j) for a in (-1,0,1,2) for j in range(2)]
    for mask in range(256):
        c=[r for i,r in enumerate(u) if (mask>>i)&1]
        brute(b,[],c,2,2,4,alloc)
    return dict(alloc)

def chain(h,S=2**24):
    b=[0]*(h+1)
    a=[-6*S]*(h+1)
    a[0]=0; a[h]=-S
    p=[(a,0)];c=[]
    for j in range(1,h+1):
        s=[-6*S]*(h+1)
        s[0]=S if j==1 else 0
        s[j]=0
        if j>1:s[j-1]=-1
        check(top(s)[:2]==[0,j],'frozen first and second')
        c.append((s,j))
    return b,p,c

def obstructions():
    rows=[]
    for h in range(2,10):
        b,p,c=chain(h)
        x=solve(b,p,c)
        check(x['individual']==h and x['optimal'] and x['upper']==h-1,'minimal obstruction')
        check(x['max_cycle_targets']==h,'all targets needed')
        for i in range(h):
            r=solve(b,p,c[:i]+c[i+1:])
            check(r['lower']==h-1,'one deletion')
        rows.append(dict(h=h,individual=h,maximum=h-1,proper_subsets=(1<<h)-1,
                         deletion_checks=h,positive_cycle_targets=x['max_cycle_targets']))
    return rows

def greedy_gap():
    b,p,c=chain(2)
    S=2**24
    # Distinct scores even after normalizing additive constants.
    samples=[c[1]]+[([S,0,-6*S-t],1) for t in range(512)]
    gaps=[s[0]-s[j] for s,j in samples]
    check(gaps==sorted(gaps),'gap order')
    check(all(top(s)[:2]==[0,j] for s,j in samples),'ordering')
    # Adding the first row precludes every other row.
    after=solve(b,p+samples[:1],samples[1:])
    best=solve(b,p,samples)
    check(not after['individual'] and best['optimal'] and best['lower']==512,'strict greedy gap')
    return dict(candidates=len(samples),gap_greedy=1,optimal=512,
                optimal_bias=best['bias'],radius=best['radius'],nodes=best['nodes'])

def scaled():
    cnt=Counter(); r=Random(3703183);S=2**24;Q=2**31
    for trial in range(12):
        b=[r.randint(-Q,Q) for i in range(10)]
        anchor=trial%10
        p=[];c=[]
        def item(gap):
            x=[-r.randint(0,150)*S+r.randrange(S) for _ in range(10)]
            x[anchor]=max(x)+gap
            return x
        for k in range(20):
            s=item(r.randint(1,90*S))
            p.append((s,anchor))
        for k in range(100):
            s=item(r.randint(1,60*S))
            c.append((s,top(s)[1]))
        z=solve(b,p,c,node_limit=500)
        check(all(verify(row,b,z['bias'],S) for row in p),'scaled protection')
        check(z['accepted']==[i for i,row in enumerate(c) if verify(row,b,z['bias'],S)],'scaled matches')
        cnt['cases']+=1;cnt['nodes']+=z['nodes'];cnt['exact']+=int(z['optimal'])
        cnt['certified_lower']+=z['lower'];cnt['certified_upper']+=z['upper']
        cnt['sum_singleton_upper']+=z['individual']
    return dict(cnt)

def invalid():
    fail=0
    for fn in [lambda:solve([0,0],[([0,0],0),([0,0],1)],[]),
               lambda:solve([0,0],[],[([0.,1.],1)]),
               lambda:solve([0,0],[],[([0],0)]),
               lambda:solve([0,0],[],[],radius=-1),
               lambda:solve([0,0],[],[([0,1],2)])]:
        try:fn()
        except (TypeError,ValueError):fail+=1
    check(fail==5,'bad records')
    return fail

if __name__=='__main__':
    result=dict(exhaustive=exhaustive(),chains=obstructions(),greedy=greedy_gap(),
                scaled_q31=scaled(),invalid_denied=invalid(),
                solver_sha256=sha256(Path(__file__).with_name('command_capacity.py').read_bytes()).hexdigest(),
                private_inputs=0,real_speech_examples=0)
    print(json.dumps(result,sort_keys=True,indent=1))
