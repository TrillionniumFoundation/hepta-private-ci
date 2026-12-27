"""Pair rewards by original delivery histories, prove strict finite-law CVaR changes."""
from shared import F,np,Counter,MODEL,FAIL,NONE
from route import link
from math import comb

UNIT=1<<80
FEES=1<<90
SAVE=10**12
N=2048
ALPHA=65536
CUTS=tuple(F(200+i,200) for i in range(81))
SIZES=(1,10,100,1000,10000,100000,1000000,10000000)
assert len(CUTS)*4*(len(SIZES)+1)*20<ALPHA

def measure(p,law,tree):
    v=law.initial_mass(p['prior_distance'])
    steps=[law.transition(t,d) for t,d in zip(p['duration'],p['drive'],strict=True)]
    emissions=[law.emission(r,np.asarray(MODEL['confusion'])) for r in p['reliability']]
    q=p['failure_probability']
    masses=[]
    for row in tree:
        z=v.copy()
        for j,A in enumerate(steps):
            z=z@A
            if j<len(row.path):
                e=row.path[j][1]
                if e==FAIL:
                    z*=q
                elif e!=NONE:
                    z*=(1-q)*emissions[j][:,e]
        masses.extend((float(z[~law.positive].sum()),float(z[law.positive].sum())))
    assert abs(sum(masses)-1)<1.e-11 and min(masses)>=-1.e-15
    ratios=[max(0.,x).as_integer_ratio() for x in masses]
    parent=max(d for a,d in ratios)
    raw=[a*(parent//d) for a,d in ratios]
    total=sum(raw)
    values=[int((UNIT*w)//total) for w in raw]
    left=UNIT-sum(values)
    assert 0<=left<len(values)
    values[raw.index(max(raw))]+=left
    return values,left

def tail(losses):
    remain=sum(losses.values())
    expense=0
    for x in sorted(losses,reverse=True):
        used=min(remain,20*losses[x])
        expense+=x*used
        remain-=used
        if remain==0:
            break
    assert remain==0
    return F(expense,FEES*sum(losses.values()))

def upper_tail(k,n):
    # For iid X in [0,1] under E(X)>=1/20, P(sum X <= k) <= numerator/denominator.
    if not 0<=20*k<n:
        return False
    return ALPHA*n**n*19**(n-k)<=20**n*k**k*(n-k)**(n-k)

def lower_hit(k,n):
    # One-sided union bound over k-subsets, inverted on the observed count.
    if k<=0:
        return F(0)
    x=ALPHA*comb(n,k)
    a=(int(x-1).bit_length()+k-1)//k
    assert 1<<(a*k)>=x
    return F(1,1<<a)

def population(donors,n):
    best=F(0)
    proof=None
    passed=[]
    for threshold,(mass,hits) in zip(CUTS,donors,strict=True):
        k=(mass+UNIT-1)//UNIT
        if not upper_tail(k,n):
            continue
        passed.append(float(threshold))
        for size,count in zip(SIZES,hits,strict=True):
            gain=F(20*size,10**8)*lower_hit(count,n)
            if gain>best:
                best=gain
                proof=dict(threshold=str(threshold),limit=k,count=count,
                      excess=str(F(size,10**8)),fraction=str(lower_hit(count,n)))
    return dict(positive=bool(best),CVaR_saved=str(best),proof=proof,
                tail_thresholds=len(passed),first=min(passed) if passed else None)

def audit(panels,tasks,law):
    before=Counter()
    after=Counter()
    donors=[[0,[0]*len(SIZES)] for t in CUTS]
    # Compare t with denominator 200. Rounding for the old tail is only upward.
    fee_saved=calls_saved=errors=0
    sample=[]
    for p,(a,meta) in zip(panels,tasks,strict=True):
        parent=a['base'][0][1]
        selected=a['greedy'][0][1]
        child=link(parent,selected)
        assert child is not None
        weights,err=measure(p,law,parent)
        pair=Counter()
        fee=calls=0
        for i,(old,new) in enumerate(zip(parent,child,strict=True)):
            assert old.q==new.q and old.n>=new.n and old.fee>=new.fee>=0
            assert old.fee<=2 and FEES%old.fee.denominator==FEES%new.fee.denominator==0
            high=int(FEES*old.fee)
            low=int(FEES*new.fee)
            for sign in (0,1):
                w=weights[2*i+sign]
                delta=FEES*(1-2*int(sign==old.q))
                before[high+delta]+=w
                after[low+delta]+=w
                pair[high+delta,low+delta]+=w
                fee+=w*(high-low)
                calls+=w*(old.n-new.n)
        assert 0<=calls<=6*UNIT and 0<=fee<=2*FEES*UNIT
        call_low=max(0,calls-6*err)
        gain_low=max(0,fee-2*err*FEES)
        baseline=meta['greedy']
        assert F(calls+6*err,UNIT)>=F(baseline['calls'])
        assert F(fee+2*err*FEES,UNIT*FEES)>=F(baseline['lower'])
        sample.append([call_low*SAVE//UNIT,gain_low*SAVE//(UNIT*FEES)])
        fee_saved+=gain_low
        calls_saved+=call_low
        errors+=err
        for j,(mass,hits) in enumerate(donors):
            threshold=(200+j)*FEES
            more=0
            excess=0
            for (old,new),w in pair.items():
                if 200*old>threshold:
                    more+=w
                    excess+=w*min(200*(old-new),200*old-threshold)
            donors[j][0]+=min(UNIT,more+err)
            excess-=err*400*FEES
            if excess>0:
                for k,amount in enumerate(SIZES):
                    hits[k]+=int(excess*10**8>=amount*200*FEES*UNIT)
    den=len(panels)*UNIT
    mu=F(fee_saved,den*FEES)
    nc=F(calls_saved,den)
    cvar=max(F(0),tail(before)-tail(after)-F(160*errors,den))
    gain=mu+nc/100+cvar/4
    return sample,dict(scale=SAVE,TV_upper=str(F(errors,den)),mean=str(mu),calls=str(nc),
                CVaR95=str(cvar),J=str(gain),positive=bool(min(mu,nc,cvar,gain)>0),
                population=population(donors,len(panels)))
