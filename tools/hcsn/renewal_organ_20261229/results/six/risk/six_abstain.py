"""Private offline calibration examples. Only outputs a proposal, never performs actions."""
from fractions import Fraction
from math import isfinite, comb, prod
from operator import index
import numpy as np

COUNTS=(4,4,4,25,10,4)
FOUR=(0,1,3,4)
SIX=tuple(range(6))
QUIET=(-1,)*6
SCALE=1000000

def require(c):
    if not c:raise ValueError('invalid grammar, calibration protocol or bound')

def _prob(x):
    v=Fraction(str(x))
    require(0<v<1)
    return v

def _real(x):
    if isinstance(x,(bool,np.bool_)) or not isinstance(x,(int,float,np.integer,np.floating)):
        raise ValueError('not a real score')
    y=float(x)
    require(isfinite(y))
    return y

def _label(x):
    y=tuple(x)
    require(len(y)==6 and not any(isinstance(j,(bool,np.bool_)) for j in y))
    y=tuple(map(index,y))
    require(y==QUIET or all(0<=j<n for j,n in zip(y,COUNTS)))
    return y

def quality(frames,prediction,best,rival):
    """Frozen optional rank score, independent of speaker, mode and reference.
    best and rival must use the same utterance score scale, larger is better.
    None means structurally ineligible even at a zero cutoff.
    """
    try:
        x=np.asarray(frames)
        if x.dtype!=np.dtype('<i2') or x.ndim!=2 or x.shape[1]!=31 or not 6<=len(x)<=4096:return None
        if _label(prediction)==QUIET:return None
        y=x.astype(np.int32)
        if (np.abs(y)>=32767).any():return None
        # A deliberate format/activity gate, not a voice detector.
        z=y[:,:25]
        if int(np.ptp(z,axis=0).max())<8:return None
        if np.count_nonzero(np.abs(np.diff(z,axis=0)).max(1)>=4)<2:return None
        margin=(_real(best)-_real(rival))/len(y)
        if not isfinite(margin) or margin<=0:return None
        return margin
    except (ValueError,TypeError,OverflowError,IndexError):
        return None

def issue(frames,prediction,best,rival,cutoff):
    """Return a six-ID candidate or six -1. The strict inequality matters at ties."""
    if cutoff is None:return list(QUIET)
    try:
        threshold=_real(cutoff)
        y=_label(prediction)
        q=quality(frames,y,best,rival)
        if q is not None and 0<=threshold<q:return list(y)
    except (ValueError,TypeError,OverflowError):
        pass
    return list(QUIET)

def _bank(speakers,columns,h):
    # Complete speaker blocks. A structurally absent row may be omitted only
    # if it can never issue. Retain every speaker, including an empty block.
    cols=tuple(columns)
    require(cols in (FOUR,SIX) and type(h) is int and h>0)
    groups=[]
    for person in speakers:
        pair=[[],[]]
        for mode,q,y,t in person:
            require(not isinstance(mode,(bool,np.bool_)) and index(mode) in (0,1))
            y=_label(y);t=_label(t)
            if q is not None:
                q=_real(q)
                require(q>0 and y!=QUIET)
            wrong=t==QUIET or any(y[j]!=t[j] for j in cols)
            pair[index(mode)].append((q,wrong))
        require(max(map(len,pair))<=h)
        groups.append(pair)
    require(len(groups)>0)
    return groups

def _order(maxima,p,beta):
    # M_(k) or logical infinity. Scores are never randomized at ties.
    n=len(maxima)
    if beta is None:
        r=((n+1)*p.numerator)//p.denominator
        k=n+1-r
        bound=Fraction(r,n+1)
        key='next_speaker_marginal_any_error_upper'
    else:
        # Largest binomial tail index acceptable for a one-sided tolerance bound.
        k=n+1;bound=Fraction(0);tail=Fraction(0)
        for j in range(n):
            tail+=comb(n,j)*p**j*(1-p)**(n-j)
            if tail>beta:break
            k=n-j;bound=tail
        key='calibration_failure_upper'
    tau=None if k>n else sorted(maxima)[k-1]
    return dict(order=k,cutoff=tau,always_abstain=tau is None,**{key:float(bound)})

def family(speakers,risk=.05,columns=SIX,h=51,beta=None,separate=False):
    """Any false action in one new complete speaker horizon. No conditional precision claim.
    beta=None uses speaker exchangeability. beta>0 instead needs independent IID speakers.
    The returned single cutoff is used in both modes.
    """
    groups=_bank(speakers,columns,h)
    p=_prob(risk);b=None if beta is None else _prob(beta)
    M=[[max((q for q,err in mode if err and q is not None),default=0.) for mode in pair] for pair in groups]
    if separate:
        parts={name:_order([m[j] for m in M],p/2,None if b is None else b/2)
               for j,name in enumerate(['p','l'])}
    else:parts={'union':_order(list(map(max,M)),p,b)}
    thresholds=[part['cutoff'] for part in parts.values()]
    cutoff=None if None in thresholds else max(thresholds)
    return dict(scope='any_false_action_per_speaker',persons=len(groups),slots=list(columns),h=h,
                cutoff=cutoff,always_abstain=cutoff is None,parts=parts,
                requested_risk=float(p),beta=None if b is None else float(b))

def _reject(counts,h,alpha,j,coverage):
    # Exact nonnegative product test, evaluated at rational u = j/SCALE.
    # Half, quarter and full stakes are averaged before comparing with 1/alpha.
    require(1<=j<=SCALE if coverage else 0<=j<SCALE)
    base=h*(j if coverage else SCALE-j)
    if coverage:delta=[SCALE*a-h*j for a,e in counts]
    else:delta=[j*a-SCALE*e for a,e in counts]
    v=sum(prod(4*base+(4//r)*d for d in delta) for r in (1,2,4))
    return v*alpha.numerator>=3*(4*base)**len(counts)*alpha.denominator

def _interval(counts,h,alpha):
    # risk null: R >= u. Coverage null: C <= u.
    # Search the smallest rejected risk and largest rejected coverage.
    lo=-1;hi=SCALE
    while hi-lo>1:
        j=(lo+hi)//2
        if _reject(counts,h,alpha,j,False):hi=j
        else:lo=j
    upper=hi
    lo=0;hi=SCALE+1
    while hi-lo>1:
        j=(lo+hi)//2
        if _reject(counts,h,alpha,j,True):lo=j
        else:hi=j
    return upper,lo

def selective(speakers,cutoffs,columns=SIX,h=51,beta=.05,target=.05,min_coverage=.01):
    """IID speaker-block ratio upper and padded coverage lower, with simultaneous grid selection.
    cutoffs must be a fixed set independent of calibration data. Only one protocol per beta.
    """
    groups=_bank(speakers,columns,h)
    grid=tuple(_real(t) for t in cutoffs)
    require(len(grid)>0 and len(set(grid))==len(grid) and min(grid)>=0)
    b=_prob(beta);goal=_prob(target);floor=_prob(min_coverage)
    alpha=b/(4*len(grid))    # 2 modes x 2 one-sided bounds x K fixed thresholds
    rows=[];eligible=[]
    for tau in sorted(grid):
        bounds={};worst=0;smallest=SCALE
        for j,name in enumerate(('p','l')):
            counts=[]
            for person in groups:
                flags=[bad for q,bad in person[j] if q is not None and q>tau]
                counts.append((len(flags),sum(flags)))
            upper,lower=_interval(counts,h,alpha)
            a=sum(x for x,y in counts);e=sum(y for x,y in counts)
            observed=sum(len(person[j]) for person in groups)
            bounds[name]=dict(rows=observed,horizon=h*len(groups),issued=a,wrong=e,correct=a-e,
                observed_accuracy_given_issue=(a-e)/a if a else None,
                observed_unconditional_success=(a-e)/observed if observed else None,
                observed_coverage=a/observed if observed else None,
                risk_upper_ppm=upper,coverage_lower_ppm=lower)
            worst=max(upper,worst);smallest=min(smallest,lower)
        ok=Fraction(worst,SCALE)<=goal and Fraction(smallest,SCALE)>=floor
        if ok:eligible.append((smallest,-worst,tau))
        rows.append(dict(cutoff=tau,modes=bounds,eligible=ok,pooled_accuracy_lower_ppm=SCALE-worst,
                         pooled_coverage_lower_ppm=smallest))
    tau=max(eligible)[-1] if eligible else None
    return dict(scope='population_ratio_of_wrong_to_issued',persons=len(groups),h=h,
        slots=list(columns),beta=float(b),risk_target=float(goal),min_coverage=float(floor),
        per_tail=[alpha.numerator,alpha.denominator],cutoff=tau,always_abstain=tau is None,
        candidates=rows)
