"""Finite-batch edit guard. No training data, labels, or trial identities are embedded."""
from math import comb

def _nat(*xs):
    if not all(type(x) is int and x>=0 for x in xs):raise ValueError('nonnegative integers required')

def certified(changed,wrong_upper=None,*,loss=1,fee=0,margin=0):
    """Worst-case paid net vs seed on changed, unreviewed rows.

    Unit gain, integer loss multiplier. A certified bound concerns the NEW
    prediction's errors restricted to exactly these changed rows.
    No such evidence means all changed rows may be wrong.
    """
    if wrong_upper is None:wrong_upper=changed
    _nat(changed,wrong_upper,loss,fee,margin)
    if loss<1 or wrong_upper>changed:raise ValueError('domain')
    low=changed-(1+loss)*wrong_upper-fee
    return dict(lower=low,accept=changed>0 and low>=margin,
                max_wrong=(changed-fee-margin)//(1+loss))

def budget(b,*,loss=1,fee=0):
    """Maximal no-feedback subset under a worst-case loss budget, zero if too costly."""
    _nat(b,loss,fee)
    if not loss:raise ValueError('loss')
    return max(0,(b-fee)//loss)

def _tail_le(N,M,n,e,denom):
    # X = new prediction errors among n draws from N, with M errors total.
    # Exact comparison P_M(X<=e) <= 1/denom. Impossible support terms are zero.
    lo=max(0,n-(N-M))
    top=min(M,n,e)
    rhs=comb(N,n)
    if lo>top:return True
    term=comb(M,lo)*comb(N-M,n-lo)
    total=0
    for k in range(lo,top+1):
        total+=term
        if denom*total>rhs:return False
        if k<top:term=term*(M-k)*(n-k)//((k+1)*(N-M-n+k+1))
    return True

def residual(N,n,e,*,family=31,alpha_recip=20,loss=1,fee=0,margin=0):
    """Finite-sample simultaneous lower bound on unreviewed rows only.

    Fix each candidate and its changed-row roster before observing feedback.
    Draw n rows uniformly without replacement from its N disagreements.
    e counts reviewed errors of the candidate, including both-wrong cases.
    Reviewed rows stay at the parent. Never reuse this bound on another roster.
    """
    _nat(N,n,e,family,alpha_recip,loss,fee,margin)
    if e>n or n>N or family<1 or alpha_recip<2:raise ValueError('sample')
    lo=e
    hi=N-n+e+1
    while lo+1<hi:
        mid=(lo+hi)//2
        if _tail_le(N,mid,n,e,family*alpha_recip):hi=mid
        else:lo=mid
    return dict(unreviewed=N-n,wrong_upper=lo-e,**certified(N-n,lo-e,loss=loss,fee=fee,margin=margin))

def exhaustive():
    """All possible finite populations of at most 14 rows, every sample size."""
    from itertools import combinations
    from collections import Counter
    tests=0
    for N in range(15):
        for n in range(N+1):
            uppers={e:residual(N,n,e,family=1)['wrong_upper']for e in range(n+1)}
            for M in range(N+1):
                # By exchangeability take the first M rows to be the errors.
                freq=Counter(sum(i<M for i in s) for s in combinations(range(N),n))
                failures=sum(c for e,c in freq.items() if M-e>uppers[e])
                assert 20*failures<=comb(N,n)
                for e,c in freq.items():
                    assert _tail_le(N,M,n,e,20)==(20*sum(v for k,v in freq.items()if k<=e)<=comb(N,n))
                tests+=1
    return tests

def design():
    out=[]
    for N in (32,128,512,2048):
        for loss in (1,2):
            for family in (1,31):
                first=next((n for n in range(N)
                    if residual(N,n,0,family=family,loss=loss,margin=1)['accept']),None)
                out.append(dict(N=N,loss=loss,family=family,first_if_perfect=first))
    return dict(exhaustive=exhaustive(),fixed_zero_errors=out)
if __name__=='__main__':
    import json
    print(json.dumps(design(),sort_keys=True))
