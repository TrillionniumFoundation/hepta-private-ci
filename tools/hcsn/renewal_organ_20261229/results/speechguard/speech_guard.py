"""Anonymous certificate functions. Fees are illustrative utility units.
No live action, real authority, cost claim or model invocation.
"""
from fractions import Fraction as F
from math import comb
from speech_policy import check,QUERY,TICKS

def drift_gate(profile,inside,external,rho,basis='both'):
    """inside percentages, external parts per thousand; rho exact rational.
    profile is the anonymous comparison for one *fixed* contrast.
    """
    if type(rho) not in (int,F) or not 0<=rho<1:return 'DENY_RANGE'
    if basis not in ('both','item','equal'):return 'DENY_BASIS'
    s=profile['signed'].get(str(inside)+'_'+str(external))
    if s is None:return 'DENY_UNMEASURED'
    item=s['item_sum']-rho*s['item_abs']
    equal=s['equal_sum_q'][0]-rho*s['equal_abs_q'][1]
    if (basis!='equal' and item<=0) or (basis!='item' and equal<=0):return 'DENY_MARGIN'
    return 'PASS_FIXED_LAW_ONLY'

def certify_verified(n,q,x,error_cap=0,head_hundredths=1,bit_hundredths=QUERY):
    """Evidence after q single alternative questions, x yes answers.
    Every no and every unqueried item keeps origin. No labels are inputs.
    """
    check(all(type(v) is int and v>=0 for v in [n,q,x,error_cap,head_hundredths,bit_hundredths])
          and 0<=x<=q<=n and n>0,'invalid audit')
    cost=n*head_hundredths+q*bit_hundredths
    worst=min(error_cap,x)
    margin=100*(x-3*worst)-cost
    return dict(worst_regressions=worst,worst_net_hundredths=margin,paid_hundredths=cost,
                strict_gain=margin>0,strict_gain_without_regression=margin>0 and worst==0)

def stop_rule(n,D,answer_stream,cap,errors=0):
    """Caller commits to the selected head and distinct audit order before feedback.
    Only the supplied yes/no bit is consumed, up to cap. No action or identifiers.
    An early failure still owes incurred fees, even if every draft is discarded.
    """
    check(type(D)==type(cap)==int and 0<=cap<=D<=n,'budget')
    if not certify_verified(n,cap,cap,errors)['strict_gain']:
        return dict(status='DO_NOT_START',q=0,x=0,sunk_hundredths=0)
    stream=iter(answer_stream)
    x=0
    for q in range(1,cap+1):
        ans=next(stream,None)
        if type(ans) is not bool:
            return dict(status='INCOMPLETE',q=q,x=x,sunk_hundredths=n+q*QUERY)
        x+=int(ans)
        v=certify_verified(n,q,x,errors)
        if v['strict_gain']:
            return dict(status='FINITE_POSITIVE',q=q,x=x,**v)
    return dict(status='REVERT',q=cap,x=x,sunk_hundredths=n+cap*QUERY)

def passage(n,D,W):
    """First profitable verified subset under uniform ordering of D changed items.
    W is used solely by the retrospective evaluator. Full exact integer counts.
    """
    check(0<=W<=D<=n and n>0,'audit population')
    denominator=comb(D,W)
    alive={0:1}
    attained=0; qsum=0; positive_net=0; hits={}
    fixed={}
    for q in range(1,D+1):
        nxt={}
        for x,ways in alive.items():
            for k in (x,x+1):
                if not 0<=W-k<=D-q:continue
                margin=100*k-n-q*QUERY
                if margin>0:
                    streams=ways*comb(D-q,W-k)
                    attained+=streams
                    qsum+=q*streams
                    positive_net+=margin*streams
                else:nxt[k]=nxt.get(k,0)+ways
        alive=nxt
        check(attained+sum(z*comb(D-q,W-k) for k,z in alive.items())==denominator,'path count')
        active=denominator-attained
        fixed_count=sum(comb(q,k)*comb(D-q,W-k) for k in range(max(0,q-D+W),min(q,W)+1)
                        if 100*k>n+q*QUERY)
        check(fixed_count<=attained,'first passage')
        for level in (50,90,95,99,100):
            if level not in hits and 100*attained>=level*denominator:
                hits[level]=dict(cap=q,p=F(attained,denominator),
                    expected_q=F(qsum+q*active,denominator),
                    expected_net_revert_failures=F(positive_net-active*(n+q*QUERY),denominator*100))
            if level not in fixed and 100*fixed_count>=level*denominator:fixed[level]=q
    return dict(first=hits,fixed=fixed)

def adverse(n,D,W,L):
    """Sharp adversarial corruption effect for a full, one-bit-per-change rule."""
    check(0<=L<=D-W<=D<=n,'error population')
    baseline=100*W-n-QUERY*D
    def value(e):
        return baseline-200*min(e,L)-100*min(max(0,e-L),W)
    safe=[e for e in range(D+1) if value(e)>0]
    e=max(safe) if safe else -1
    return dict(max_profitable_flips=e,last_positive_hundredths=value(e) if e>=0 else None,
                next_hundredths=value(e+1) if e<D else None,
                zero_harm_tolerance=0 if L else D)

def per_item_bound(profile,n,g,inside=5,external=1,rho=F(1,10)):
    """Common conservative pressure margin for volume- and group-weighting.
    rho is relative group mass tilt. Valid solely for the registered cost profile.
    """
    check(type(rho) in (int,F) and 0<=rho<1,'rho')
    s=profile['signed'][str(inside)+'_'+str(external)]
    item=F(s['item_sum']-rho*s['item_abs'],n*10**7)
    equal=F(s['equal_sum_q'][0]-rho*s['equal_abs_q'][1],g*10**7*TICKS)
    z=min(item,equal)
    return z/(1+rho if z>=0 else 1-rho)

def select_fixed(parts,overhead=None,feedback=False,known_pressure=False,inside=5,external=1,rho=F(1,10)):
    """Offline menu study only. Never makes a service call or a deployment grant.
    Both partitions and both weighting schemes must clear all extra fees.
    """
    if known_pressure is not True:return dict(status='DENY_UNSUPPORTED')
    if type(overhead) not in (int,F) or overhead<0:return dict(status='DENY_UNPRICED')
    policies=('askA','askP','askW','AW','AP','PA','APW') if feedback is True else ('A','P','W')
    scores={}
    for key in policies:
        margins=[]
        for tag in ('full','unique'):
            d=parts[tag]
            policy=d['comparisons'][key+'-B']
            if drift_gate(policy,inside,external,rho)=='DENY_UNMEASURED':
                return dict(status='DENY_UNMEASURED')
            margins.append(per_item_bound(policy,d['n'],d['groups'],inside,external,rho))
        scores[key]=min(margins)-overhead
    best=max(scores,key=scores.get)
    if scores[best]<=0:return dict(status='DENY_NO_MARGIN',margins=scores)
    return dict(status='OFFLINE_ONLY',choice=best,margins=scores)

def fixed_cap(n,D,W,budget):
    """Verify at fixed cap, releasing accepted changes only when profitable."""
    den=comb(D,W)
    p=total=0
    for x in range(max(0,budget+W-D),min(W,budget)+1):
        mul=comb(budget,x)*comb(D-budget,W-x)
        cost=n+QUERY*budget
        ok=100*x>cost
        p+=int(ok)*mul
        total+=((100*x if ok else 0)-cost)*mul
    return dict(p=F(p,den),net=F(total,100*den))
