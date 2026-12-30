"""Independent arithmetic review of HIA role/retry reports, Python stdlib only.
Optionally verify five pinned upstream files. They are never executed.
No actor, network, training, device or live task is invoked.
"""
import argparse
from collections import Counter
from fractions import Fraction as F
from hashlib import sha1,sha256
from itertools import product
import json
from math import gcd
from pathlib import Path
from struct import pack

TIP='9aa6cccb65760ae3d9260a7a61d0a7549063c3fd'
BLOBS={
    'conditional_retry.hepta':'7cc8808fefa7f825dacbccbf626d56e2dcaca1c1',
    'ordered_counts.hepta':'ea4f856f59f58133402cdcf625204980261d2b92',
    'role_vectors.hepta':'332a634f41913f2ddcdaf1fd90f9357d4a856a57',
    'README_ZH.md':'0c4c2c3ad112c6903dfd3776eb75fb3b3638250c',
    'evidence.json':'d7b79218cb4b24d44b64735fd7fc08d460d3d90c',
}
Q=2**24
WEIGHTS='3c9639efa33ff9fe5b5cec66eb412ad597b7f02f06197e7284d3f4e7e6b9be89'

def check(ok,label):
    if not ok:
        raise ArithmeticError(label)

def one_minus_exp(x):
    # Even partial sum of x-x^2/2!+... <= 1-exp(-x) <= next odd sum.
    term=F(1)
    summation=F(0)
    for i in range(1,31):
        term*=x/i
        summation+=term if i%2 else -term
    return summation,summation+term*x/31

def band(t,q):
    if t in (0,16):
        return q*t//16,q*t//16
    a,b=one_minus_exp(F(t,16))
    c,d=one_minus_exp(F(1))
    left,right=q*a/d,q*b/c
    lo=left//1
    check(lo<left<=right<lo+1,'unique threshold cell')
    return lo,lo+1

BANDS=[band(t,Q) for t in range(17)]

def scores(n,s,f,t,bits=24):
    check(1<=n<=Q and 0<=s and 0<=f and s+f<=n and 0<=t<=16,'input bounds')
    q=1<<bits
    lo,hi=BANDS[t] if bits==24 else band(t,q)
    return q*s-hi*n,q*(n-f)-lo*n

def label(pair):
    low,high=pair
    return 'retry' if low>0 else 'stop' if high<=0 else 'defer'

def joint(q,r,l,h,t):
    check(max(0,q+r-Q)<=l<=h<=min(q,r),'joint feasible')
    low,high=BANDS[t]
    return Q*(r-h)-high*(Q-q),Q*(r-l)-low*(Q-q)

def additional(n,s,f,t):
    # Minimum new successes, or minimum new failures, holding opposite
    # observations fixed. None means the available missing rows cannot suffice.
    u=n-s-f
    lo,hi=BANDS[t]
    ns=max(0,n*hi//Q+1-s)
    nf=max(0,n-f-n*lo//Q)
    return ns if ns<=u else None,nf if nf<=u else None

def compute():
    coeff=[v for lo,hi in BANDS for v in (hi,Q,-Q,-hi,lo,Q,-Q,-lo)]
    raw=pack('<136q',*coeff)
    check(sha256(raw).hexdigest()==WEIGHTS,'exact coefficient digest')
    counts=Counter()
    checks=0
    for n in range(1,17):
        for s in range(n+1):
            for f in range(n-s+1):
                u=n-s-f
                for t in range(17):
                    pair=scores(n,s,f,t)
                    # Construct an algebraically compatible joint interval.
                    check(joint(Q-n,s+u,0,u,t)==pair,'joint and ordered dots')
                    name=label(pair)
                    counts[name]+=1
                    if name=='defer':
                        actual=(next((j for j in range(u+1)
                                      if label(scores(n,s+j,f,t))=='retry'),None),
                                next((j for j in range(u+1)
                                      if label(scores(n,s,f+j,t))=='stop'),None))
                        check(actual==additional(n,s,f,t),'minimal evidence')
                        checks+=2
    check(counts=={'retry':4497,'stop':6914,'defer':5045},'archived counts')
    # Artificial evidence and authorization gates, never actual approval.
    proposal=lambda flags,spent:(label(scores(8,7,1,8))=='retry' and
                                 spent+8+1<=16 and all(flags))
    offers=[sum(proposal(flags,spent) for flags in product((0,1),repeat=5)) for spent in (7,8)]
    check(offers==[1,0],'flags and budget')
    check(additional(8,1,1,8)==(4,3),'eight-member branch')
    # For U=0, a deferred numerator exists precisely in (n*lo/Q,n*hi/Q].
    lo,hi=BANDS[8]
    n=next(n for n in range(1,Q+1) if n*hi//Q>n*lo//Q)
    s=n*hi//Q
    _,exact_upper=one_minus_exp(F(1,2))
    denom_lower,_=one_minus_exp(F(1))
    check(F(s,n)>exact_upper/denom_lower,'certified positive sign')
    resolution={bits:scores(n,s,n-s,8,bits) for bits in (24,25,26)}
    check([label(resolution[b]) for b in resolution]==['defer','defer','retry'],'precision contrast')
    # Sum floor(d*a/Q) from 1 through Q. Each interior band has width 1.
    def floors(a):
        return ((a-1)*(Q-1)+gcd(a,Q)-1)//2+a
    return dict(sha256=sha256(raw).hexdigest(),bytes=len(raw),ordered=dict(counts),
        common_dot_pairs=sum(counts.values()),minimal_completion_checks=checks,
        need_success_or_failure=additional(8,1,1,8),gates_boundary_then_over_budget=offers,
        fee8=dict(band=[lo,hi],smallest_complete_defer=dict(D=n,S=s,F=n-s,U=0),
                  integer_scores=resolution,complete_deferrals_in_Q24_domain=floors(hi)-floors(lo),
                  possible_complete_pairs=Q*(Q+3)//2),
        scope='offline arithmetic only, no HIA program or service run')

def verify(data,calculated):
    for k,oid in BLOBS.items():
        v=data[k]
        check(sha1(b'blob '+str(len(v)).encode()+b'\0'+v).hexdigest()==oid,'pinned upstream file')
    evidence=json.loads(data['evidence.json'])
    for k,v in data.items():
        if k.endswith('.hepta'):
            check(sha256(v).hexdigest()==evidence['hia'][k[:-6]]['source_sha256'],'HIA source identity')
    check(calculated['sha256']==evidence['hia']['coefficients_sha256'] and
          calculated['ordered']==evidence['ordered_counts']['results'],'evidence agreement')
    sizes=list(evidence['replay']['by_size'].values())
    pairs=list(evidence['replay']['comparison'].values())
    check(len(sizes)==len(pairs)==3 and all(v['choices']==sizes[0]['choices'] for v in sizes),
          'shared action trace')
    check(all(v['roles'][role]['changed_words']==0 for v in pairs for role in ('Decision','Router')),
          'role decisions equal')
    check(all(v['conditional']['archive_offers']==0 and
              v['conditional']['first_selected_second_positive']=={'defer':7} and
              v['conditional']['simulated_failure_explicit_law_offers']==7 for v in sizes),
          'synthetic versus archived offers')
    return dict(files=len(BLOBS),registered_tiers=len(sizes),archived_offers=0,
                scope='pinned stored evidence only, backbone and HIA not rerun')

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--upstream',type=Path,help='pinned research/hcsn_rolehia_20261229 directory')
    args=parser.parse_args()
    calculated=compute()
    result=dict(upstream_tip=TIP,recomputed=calculated)
    if args.upstream:
        result['source_checks']=verify({k:(args.upstream/k).read_bytes() for k in BLOBS},calculated)
    print(json.dumps(result,indent=2,sort_keys=True))
