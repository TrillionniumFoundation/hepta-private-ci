"""Two-point, finite-sample lower bounds for a seven-channel Bernoulli interface."""
from ranges import np, UNIT, C, F, I, CUT, direct_observe, quantized, physical_witness, digest
from study import (BASE, HERE, DRAFT, quotient, actor, solve, action, gradient, N, population,
                   g, meta, json)
from witness import alternatives
from math import isqrt
assert digest(HERE/'consequences.json')=='a024281a2e2337b8ed9ef94138c21e229d493ea7bfc9fd7bbb352bb96da70022'
SEED=381150934


def power_lower(a,n):
    """Integer dyadics rounded down, in units 1/UNIT."""
    assert 0<=a<=UNIT and n>=0
    y=UNIT
    while n:
        if n&1:
            y=y*a//UNIT
        n>>=1
        a=a*a//UNIT
    return y


def affinity_lower(a,b):
    product=UNIT
    for x,y in zip(a,b,strict=True):
        assert 0<x.lo<=x.hi<UNIT and 0<y.lo<=y.hi<UNIT
        rho=isqrt(x.lo*y.lo)+isqrt((UNIT-x.hi)*(UNIT-y.hi))
        assert 0<rho<=UNIT
        product=product*rho//UNIT
    return product


def floor_10(numer,denom):
    return max(0,10**10*numer//denom)


def bounds(rho):
    levels={}
    for depth in (16,20,24,28,32):
        n=1<<depth
        bc2=power_lower(rho,2*n)
        tv_hi=min(UNIT,isqrt(UNIT*(UNIT-bc2))+1)
        levels[depth]=dict(min_error=floor_10(UNIT-tv_hi,2*UNIT),
             min_reject_unconditional=floor_10(9*UNIT-10*tv_hi,10*UNIT),
             min_reject_conditional=floor_10(9*UNIT-10*tv_hi,9*UNIT))
    # If affinity^(2n)>0.19, every always-answer method has worst-case error >5%.
    lo,hi=0,1
    while 100*power_lower(rho,2*hi)>19*UNIT:
        hi*=2
    while hi-lo>1:
        mid=(lo+hi)//2
        if 100*power_lower(rho,2*mid)>19*UNIT:
            lo=mid
        else:
            hi=mid
    return dict(lower_scaled_1e10=levels,minimum_n_for_5pct=lo+1)


def run():
    witnesses=json.loads((HERE/'consequences.json').read_bytes())['counterexamples']
    worlds=population(N)
    a=direct_observe(quotient(BASE['core']['raw']))
    results={}
    rng=np.random.default_rng(SEED)
    numerical={}
    for name,record in witnesses.items():
        depth=int(name[1:])
        cell=quantized(a,depth)
        t=solve(dict(alternatives(cell))[record['direction']])
        assert physical_witness(t)
        b=direct_observe(t)
        results[name]=bounds(affinity_lower(a,b))
        if name!='b10':
            continue
        p=worlds[record['world']]
        s=g.CTX.initial(p)
        for exponent in (16,20,24):
            n=1<<exponent
            arms={}
            for tag,means in [('clean',a),('alternative',b)]:
                data=rng.binomial(n,np.array([q.mid()/UNIT for q in means]),size=(32,7))/n
                row=dict(n=32,direct_wrong=0,gradient_wrong=0,direct_failure=0,
                         gradient_failure=0,disagree=0)
                for y in data:
                    decisions=[]
                    for method in ('direct','gradient'):
                        try:
                            theta=solve(y) if method=='direct' else gradient(y,CUT,DRAFT)[0]
                            chosen=action(p,s,actor(theta))
                            row[method+'_wrong']+=int(chosen!=record[tag])
                            decisions.append(chosen)
                        except (ValueError,RuntimeError,ArithmeticError):
                            row[method+'_failure']+=1
                    if len(decisions)==2:
                        row['disagree']+=int(decisions[0]!=decisions[1])
                arms[tag]=row
            numerical[exponent]=arms
    return dict(**meta('witness.py','risk.py','RISK.md','consequences.json'),
                seed=SEED,bounds=results,illustrative=numerical)


if __name__=='__main__':
    print(json.dumps(run(),indent=2,sort_keys=True,allow_nan=False))
