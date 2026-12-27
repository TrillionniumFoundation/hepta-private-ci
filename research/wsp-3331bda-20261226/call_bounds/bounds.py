"""Exact lower certificates from published paired-world counts. No floating decisions."""
from pathlib import Path
from fractions import Fraction as F
from hashlib import sha256
from math import comb, factorial, prod
from functools import cache
import json,sys
SCALE=1<<40
SOURCE='a819d3b0eefc1cfaf9496e11777174bbab5220608b486216cc7591275a3accdc'
PLAN='25cc9d4ed1e8919484fc8b6661ac815546d0676dc29ce3396e2339df5b409830'
def pin(path):return sha256(Path(path).read_bytes()).hexdigest()
def last(hi,accept):
    assert not accept(hi)
    lo=0
    while hi-lo>1:
        mid=(hi+lo)//2
        if accept(mid):lo=mid
        else:hi=mid
    assert (not lo or accept(lo)) and not accept(lo+1)
    return lo

def exact_tail(n,k,d,m,alpha):
    if not k:return False
    a,b=alpha.numerator,alpha.denominator
    q=d-m
    if q==0:return False
    term=q**n
    lower=term
    for j in range(1,k):
        term=term*(n-j+1)*m//(j*q)
        lower+=term
    return lower*b>=(b-a)*d**n

@cache
def count_bound(n,k,alpha,d=SCALE):
    assert 0<=k<=n and 0<alpha<1
    return last(d,lambda m:exact_tail(n,k,d,m,alpha))

def hist(counts,n,d=SCALE):
    assert len(counts)==21 and d%(1<<18)==0
    assert list(counts)==sorted(counts) and counts[0]>=0 and counts[-1]<=n
    h=[(0,n-counts[-1])]
    prev=0
    for j,k in enumerate(counts):
        if k>prev:h.append(((4*d)>>j,k-prev))
        prev=k
    assert sum(k for _,k in h)==n
    return h

def reject(h,m):
    assert m>0
    n=sum(k for _,k in h)
    # For s=1/2**j multiply by 4096*m in every observation.
    total=0
    for j in range(13):
        num=prod((((1<<j)-1)*m+x)**c for x,c in h)
        total+=num<<((12-j)*n)
    return total>26000*(4096*m)**n

def integrate(probs):
    s=F(0);v=F(0)
    for j,p in enumerate(probs):
        v=max(v,p)
        s+=F(4,1<<(j+(j+1<len(probs))))*v
    return s

def group(rows):
    n=512
    rows=sorted(rows,key=lambda x:x['j'])
    assert len(rows)==21
    details=[];new=[];old=[];obs=[]
    for j,r in enumerate(rows):
        k=r['successes']
        a=F(1,800<<j)
        assert r['j']==j and r['n']==n and F(r['threshold'])==F(4,1<<j)
        assert F(r['alpha_coordinate'])==a and r['A']==10+j
        p=F(r['event_probability_lower'])
        assert p==(F(k,3*n*(1<<((10+j+k-1)//k))) if k else 0)
        assert F(r['expected_task_calls_saved_lower'])==p*F(4,1<<j)
        if k:assert comb(n,k)*p**k<a
        m=count_bound(n,k,a)
        details.append([k,m])
        obs.append(k)
        old.append(p)
        new.append(max(p,F(m,SCALE)))
    h=hist(obs,n)
    mix=last(6*SCALE,lambda m:reject(h,m))
    lower=dict(old=integrate(old),tail=integrate(new),mixture=F(mix,SCALE))
    lower['joint']=max(lower.values())
    return dict(points=details,mix=mix,calls=lower,empirical_rounded=F(sum(x*c for x,c in h),n*SCALE))

def previous(x):
    vals=[]
    for M,L in [(9090,14),(15150,15),(21210,15)]:
        vals.append(2*M/sum(F(L**k,factorial(k)) for k in range(25)))
    assert vals==list(map(F,x['original_three_family_error_upper']))
    assert sum(vals)+F(1,100)==F(x['combined_four_analysis_error_upper'])
    all_error=sum(vals)+F(1,100)+F(1,500)
    assert all_error<F(1,20)
    return all_error

def run(data):
    assert sha256(data).hexdigest()==SOURCE
    x=json.loads(data)
    assert not x['all_world_implementation_proof_completed'] and not x['deployment_eligible']
    assert not x['external_population_validity_verified'] and not x['original_42_gates_revised']
    table=x['all_computed_bounds']
    assert len(table)==84
    groups={};pooled={}
    for name in ('fosd_direct','fosd_adam'):
        pair=[]
        for label in ('iid','ood'):
            rows=[q for q in table if (q['candidate'],q['cohort'])==(name,label)]
            item=group(rows)
            groups[name+'_'+label]=item;pair.append(item)
        pooled[name]={k:sum(t['calls'][k] for t in pair)/200 for k in pair[0]['calls']}
    assert pooled['fosd_direct']['old']==F(12431,157286400)
    assert pooled['fosd_adam']['old']==F(743,31457280)
    return dict(source=SOURCE,plan=PLAN,grid=SCALE,groups=groups,pooled_J=pooled,error=previous(x),
        fresh_worlds=0,reads_outcomes=False,original_gates_changed=False,all_domain_implementation_proved=False,
        own_law_only=True,active=False)

if __name__=='__main__':
    assert __debug__ and pin('PROTOCOL.zh.md')==PLAN
    r=run(Path(sys.argv[1]).read_bytes())
    print(json.dumps(r,default=str,sort_keys=True,indent=2))
