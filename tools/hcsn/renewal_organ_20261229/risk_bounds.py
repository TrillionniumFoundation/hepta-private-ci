"""Rational certificates, symmetry checks and executable counterexamples."""
from pathlib import Path
from fractions import Fraction as F
from math import comb,log,ceil
from itertools import combinations
from collections import Counter
from hashlib import sha256
import sys,json
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import risk_model as r
import risk_cases as env
import track as t

ERR=F(3,100)
ALPHA=F(1,12800)
GAMMA=F(99,100)
Z=ERR/(1-ERR)


def tail(n,k):
    return F(sum(comb(n,i)*3**i*97**(n-i) for i in range(k,n+1)),100**n)


def timeout(n,m):
    # Unfinished forces strictly fewer than 4*m true-oriented net votes.
    return tail(n,(n-r.HIGH*m)//2+1)


def depth(options):
    if len(options)==1:return 0
    i,j=r.split(options)
    parts=[tuple(p for p in options if (p[i]==j)==b) for b in (True,False)]
    t.need(all(parts),'improper split')
    return 1+max(map(depth,parts))


def risk():
    depths=[depth(r.choices(n)) for n in (2,3,4)]
    t.need(depths==[0,1,4],'orientation')
    m=2*(16+max(depths))
    t.need(m*r.MAJ==r.BUDGET and m*tail(9,5)>ALPHA and m*Z**3>ALPHA,'calibration')
    bounds={
        'majority':(m*tail(r.MAJ,6),F(0)),
        'wald':(m*Z**r.HIGH,timeout(r.BUDGET,m)),
        'wald_shared':((m+16)*Z**r.HIGH,timeout(r.BUDGET,m+16)),
        'cycle':((m+8+16+1+1)*Z**4,timeout(r.BUDGET-r.SPEC,m))}
    result={}
    for method,(wrong,tmo) in bounds.items():
        loss=wrong+tmo
        t.need(loss<=ALPHA and 1-r.STEPS*loss>=GAMMA,'risk limit')
        result[method]=dict(wrong=float(wrong),wrong_fraction=str(wrong),timeout=float(tmo),
            complete_correct=float(1-loss),conditional_wrong=float(wrong/(1-loss)),
            horizon_any_bad=float(r.STEPS*loss),horizon_perfect=float(1-r.STEPS*loss))
    return dict(depths=depths,methods=result,poll_error={str(h):float(Z**h/(1+Z**h)) for h in (2,4)},
                majority9=float(m*tail(9,5)),wald3=float(m*Z**3),
                local_cycle_wrong=float((m+2+4+1+1)*Z**4))


def binary_kl(q,p):
    return (q*log(q/p) if q else 0)+((1-q)*log((1-q)/(1-p)) if q!=1 else 0)


def information():
    k=float((1-2*ERR)*log(1/Z))
    rate=binary_kl(float(GAMMA-ALPHA),float(ALPHA))/k
    ceilings={}
    for budget in (0,8,16,24,32,40,45,46):
        lo,hi=float(ALPHA),1.
        for _ in range(80):
            mid=(lo+hi)/2
            if 16*binary_kl(mid,float(ALPHA))<=budget*k:lo=mid
            else:hi=mid
        ceilings[budget]=min(1.,hi+float(ALPHA))
    return dict(bit_kl=k,per_alternative=rate,all_expected=16*rate,
                new_access_expected=8*rate,hard_budget=ceil(16*rate),
                min_added_hard=ceil(8*rate),coverage_ceiling=ceilings)


def parts(n,least=1):
    if not n:
        yield ()
        return
    for i in range(least,n+1):
        for p in parts(n-i,i):yield (i,)+p


def cycle_lemma():
    masks=[sum(1<<i for i in s) for n in (0,2,3,4) for s in combinations(t.ID,n)]
    counts=Counter()
    for part in parts(t.N):
        index=0
        cycles=[]
        image=[0]*t.N
        moved=0
        for size in part:
            if size>1:
                mask=((1<<size)-1)<<index
                cycles.append(mask)
                moved|=mask
            for i in range(size):image[index+i]=1<<(index+(i+1)%size)
            index+=size
        t.need(index==16 and len(cycles)<=8,'cycles')
        counts['types']+=1
        for D in masks:
            counts['sets']+=1
            if not moved&~D:
                counts['outside_correct']+=1
            elif any(not c&D for c in cycles):
                counts['missed_cycle']+=1
            else:
                t.need(any((D>>i)&1 and image[i]&~D for i in t.ID),'missing crossing')
                counts['crossing']+=1
    return counts


def local(S):
    yield t.ID
    for n in (2,3,4):
        for D in combinations(S,n):
            for o in r.choices(n):
                p=list(t.ID)
                for i,j in enumerate(o):p[D[i]]=D[j]
                p=tuple(p)
                if t.distance(p)<=2:yield p


def exact_cases():
    stats=Counter()
    old=(t.ID,t.ID)
    for c in local(t.ID):
        stats['permutations']+=1
        for b in (r.inv(c),t.ID):
            s=env.run(old,(c,b),(0,)*r.BUDGET,'cycle')
            t.need(s.mapping()==(c,b),'noiseless')
            stats['attempts']+=1
            stats['maximum']=max(stats['maximum'],s.calls)
    t.need(stats['permutations']==6701,'missing')
    return stats


def limit_mask():
    # A rows with old label <8. B columns j=oldB[x] with x>=8.
    old=(t.ID,t.ID)
    counts=[]
    for e in (0,1):
        S=t.ID[8:] if e==0 else t.ID[:8]
        M=0
        for p in local(S):
            for i in t.ID:
                for j in t.ID:
                    if not r.hidden(old,(e,i,j)):t.need((p[i]==j)==(i==j),'masked difference')
            M+=1
        counts.append(M)
    n=counts[0]*counts[1]
    return dict(counts=counts,worlds=n,max_unconditional_coverage=float(n*ALPHA/(n-1)),
                worst_conditional_success=1/n)


def counterexamples():
    old=(t.ID,t.ID)
    swap=(1,0)+t.ID[2:]
    out={}
    for name,b,k in [('rare_iid',swap,4),('nonbijective',(1,)+t.ID[1:],2)]:
        noise=tuple(32<=i<32+k for i in range(r.BUDGET))
        s=env.run(old,(t.ID,b),noise,'cycle')
        t.need(s.calls==64 and s.mapping()==old and s.status=='shared','false pass')
        prob=ERR**k*(1-ERR)**(s.calls-k)
        if k==2:t.need(prob>ALPHA,'bijection required')
        out[name]=dict(false_shared=True,calls=s.calls,flips_one_based=list(range(33,33+k)),
                       iid_exact_transcript=float(prob))
    # Probabilities of disjoint common modes. Every fixed query has exactly 3% marginal error.
    # Mode 1 inverts all distinguishing responses, mode 2 all non-distinguishing responses.
    worlds=(old[0],swap)
    modes=[]
    for prob,kind in [(94,'honest'),(3,'spoof'),(3,'other')]:
        s=r.Policy(old)
        while s.next_query() is not None:
            e,i,j=s.next_query()
            diff=(worlds[e][i]==j)!=(old[e][i]==j)
            flip=(kind=='spoof' and diff) or (kind=='other' and not diff)
            s.observe((worlds[e][i]==j)^flip)
        modes.append(dict(percent=prob,mode=kind,status=s.status,calls=s.calls,
                          wrong=s.mapping() is not None and s.mapping()!=worlds))
    t.need(modes[1]['wrong'],'spoof')
    out['correlated']=modes
    shifted=(1,0,3,2,5,4)+t.ID[6:]
    for title,target,noise in [('budget',old,tuple(i%2 for i in range(r.BUDGET))),
                             ('unsupported',(shifted,t.ID),(0,)*r.BUDGET)]:
        s=env.run(old,target,noise,'cycle')
        t.need(s.mapping() is None and s.memory==tuple(map(t.rows_for,old)),'rollback')
        if title=='budget':t.need(s.calls==r.BUDGET,'budget')
        out[title]=dict(calls=s.calls,flags=s.flags,unchanged=True)
    return out


def main():
    raw=(ROOT/'risk_protocol.json').read_bytes()
    t.need(json.loads(raw)==json.loads(json.dumps(env.protocol())),'unfrozen')
    return dict(protocol=sha256(raw).hexdigest(),risks=risk(),lower=information(),
        structural=cycle_lemma(),exhaustive=exact_cases(),masked=limit_mask(),
        controls=counterexamples(),service_actions=0)


if __name__=='__main__':print(json.dumps(main(),sort_keys=True,indent=1))
