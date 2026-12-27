"""Second implementation. Verify supplied adjacent points and enumerate tiny experiments."""
from fractions import Fraction as Q
from math import comb
from itertools import product
from pathlib import Path
import json,sys
def tail(n,k,m,den):
    return den**n-sum(comb(n,i)*m**i*(den-m)**(n-i) for i in range(k))
def check_mix(samples,m):
    # Independently factor out the zeros, then evaluate all nonzero terms.
    den=4096*m
    a=0
    for i in range(13):
        u=1<<(12-i)
        v=1
        for x in samples:
            v*=den+u*(x-m)
        a+=v
    return a>26000*den**len(samples)
def audit(src,rec):
    d=1<<40
    assert rec['grid']==d
    allrows=src['all_computed_bounds']
    out={}
    for name in ['fosd_direct','fosd_adam']:
        for phase in ('iid','ood'):
            key=name+'_'+phase
            r=rec['groups'][key]
            rows=sorted((q for q in allrows if q['candidate']==name and q['cohort']==phase),key=lambda q:q['j'])
            assert len(rows)==len(r['points'])==21
            levels=[Q(0),Q(0)]
            integrals=[Q(0),Q(0)]
            obs=[];prev=0
            for raw,(k,v) in zip(rows,r['points']):
                j=raw['j']
                assert 0<=prev<=k==raw['successes']<=512 and raw['n']==512
                a=Q(1,800*2**j)
                for u in range(max(1,v),v+2):
                    assert (tail(512,k,u,d)*a.denominator<=d**512)==(u==v)
                threshold=Q(4,1<<j)
                assert threshold==Q(raw['threshold'])
                obs.extend([int(threshold*d)]*(k-prev))
                prev=k
                # Construct a feasible extremal distribution from the jumps.
                for t,s in enumerate((Q(raw['event_probability_lower']),max(Q(raw['event_probability_lower']),Q(v,d)))):
                    h=max(levels[t],s)
                    integrals[t]+=threshold*(h-levels[t])
                    levels[t]=h
            obs.extend([0]*(512-len(obs)))
            v=r['mix']
            assert (v==0 or check_mix(obs,v)) and not check_mix(obs,v+1)
            assert Q(sum(obs),512*d)==Q(r['empirical_rounded'])
            m=Q(v,d)
            vals=dict(old=integrals[0],tail=integrals[1],mixture=m,joint=max(m,*integrals))
            assert vals=={k:Q(x) for k,x in r['calls'].items()}
            out[key]=vals
        assert {a:(out[name+'_iid'][a]+out[name+'_ood'][a])/200 for a in vals}=={
             k:Q(v) for k,v in rec['pooled_J'][name].items()}
    total=sum(map(Q,src['original_three_family_error_upper']))+Q(3,250)
    assert Q(rec['error'])==total<Q(1,20)
def toy():
    import bounds as b
    cases=0
    for n in range(1,7):
        for alpha in (Q(1,2),Q(1,5),Q(1,800)):
            L=[b.count_bound(n,k,alpha,128) for k in range(n+1)]
            assert L[0]==0 and L==sorted(L)
            for p in range(129):
                risk=sum(comb(n,i)*p**i*(128-p)**(n-i) for i in range(n+1) if L[i]>p)
                assert Q(risk,128**n)<=alpha
                cases+=1
    # Enumerate ordered iid samples. Directly check the product expectation.
    for n in range(1,6):
        for law in ((1,1,1),(10,1,2),(20,0,1),(7,5,0)):
            mass=sum(law);mu=law[1]+4*law[2]
            scale=4096*mu
            total=0;risk=0
            for row in product(range(3),repeat=n):
                v=1
                for e in row:v*=law[e]
                xs=[(0,mass,4*mass)[i] for i in row]
                h=[(x,xs.count(x)) for x in set(xs)]
                a=0
                for j in range(13):
                    w=1
                    for x in xs:w*=scale+(x-mu)*(1<<(12-j))
                    a+=w
                assert (a>26000*scale**n)==b.reject(h,mu)
                total+=a*v
                if b.reject(h,mu):risk+=v
            assert total==13*(scale*mass)**n
            assert risk*2000<=mass**n
            cases+=1
    assert b.last(6*b.SCALE,lambda m:b.reject([(0,512)],m))==0
    assert 0<b.last(6*b.SCALE,lambda m:b.reject([(4*b.SCALE,512)],m))<4*b.SCALE
    return cases
if __name__=='__main__':
    assert __debug__
    a,b=map(lambda f:json.loads(Path(f).read_bytes()),sys.argv[1:3])
    audit(a,b)
    print('84 count brackets, 4 mixture brackets and',toy(),'small sample definitions passed')
