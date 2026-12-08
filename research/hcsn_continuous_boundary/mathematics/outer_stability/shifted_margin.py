"""Explicit renewal poles and an outward shifted-half-plane loop certificate.

This strengthens the linear boundary input/output margin. It does not
prove nonlinear full-law stability or a weighted-state semigroup theorem.
"""
import hashlib
import json
from pathlib import Path
import time

import mpmath as mp

from verified_small_gain import (UnresolvedInterval, constants, entire_divided,
                                iv, occupation, real)

ROOT=Path(__file__).resolve().parent


def shifted_root(frequency,decay,c):
    a=c['v']**2-4*c['D']*real(decay)
    if a.a<=0:raise ValueError('The chosen line must lie right of the Brownian cut')
    b=4*c['D']*real(frequency)
    realpart=iv.sqrt((iv.sqrt(a*a+b*b)+a)/2)
    return iv.mpc(realpart,b/(2*realpart))


def interval_response(frequency,boundary,decay='.05'):
    c=constants(boundary)
    v,D,r,q,g,tau,k,j,scale=(c[n] for n in ['v','D','r','q','g','tau','k','j','scale'])
    s=iv.mpc(-real(decay),real(frequency))
    root=shifted_root(frequency,decay,c)
    d=2/(root+v);kz=s*d;w=kz*g;Hz=iv.exp(-w)
    E,E2=entire_divided(w,1),entire_divided(w,2)
    renewal_length=tau+g*d
    flow=j*d/(renewal_length*entire_divided(s*renewal_length,1))
    delay=iv.exp(-s*tau)
    unit=(g*d*E,d*Hz,g*d*d*E)
    linear=(g*D*d*d+v*g*g*d*d*E2,
            D*d*d+v*g*d*d*E,
            D*g*d*d/v+D*g*d**3+v*g*g*d**3*E2)

    def exponential(lam):
        divided=g*entire_divided((kz-lam)*g,1)
        Hlam=iv.exp(-lam*g);denominator=D*(kz+lam)+v
        return (Hlam*divided/denominator,
                Hlam*(iv.exp(-(kz-lam)*g)-lam*divided)/denominator,
                ((D*lam+v)*Hlam*divided-D*(1-Hlam))
                /((D*kz+v)*(D*lam+v)*denominator))

    def active(triple):
        value,derivative,occupation_derivative=triple
        return -s*j*occupation_derivative+delay*flow*value-j*derivative

    ek,e2k=exponential(k),exponential(2*k)
    call=q/(r*k*scale)*(k*active(linear)+active(ek)-active(unit))
    risk=c['amplitude']*(2*active(ek)-active(e2k))
    discounted_age=(c['delta']-iv.exp(-s*tau))/(s-r)
    age_mass=tau*entire_divided(s*tau,1)
    call+=(j*(c['reset_value_b']*c['missing']/r-q/r*tau)
           +flow*(c['reset_value']*discounted_age-c['intervention']*age_mass))/scale
    risk+=c['amplitude_b']*j*(2*occupation(k,c)-occupation(2*k,c))
    risk+=j*c['risk_reset_b']*c['missing']/r+flow*c['risk_reset']*discounted_age
    return flow,call,risk


def loop_interval(frequency,boundary,decay='.05'):
    c=constants(boundary)
    _,call,risk=interval_response(frequency,boundary,decay)
    s=iv.mpc(-real(decay),real(frequency))
    return c['coefficient']*(-c['gc']*call+c['gr']*risk)/(c['alpha']+s)


def tail_bound(boundary,decay='.05',radius=100):
    """Every Re(s)>=-decay and |s|>=radius, with decay<=alpha/2."""
    c=constants(boundary);W,eps=real(radius),real(decay)
    v,D,r,q,g,tau,k,j,S=(c[n] for n in ['v','D','r','q','g','tau','k','j','scale'])
    assert eps.a>=0 and eps.b<c['alpha'].a/2 and eps.b<v.a*v.a/(4*D.b)
    root_real=iv.sqrt((iv.sqrt(v**4-8*v*v*D*eps+16*D*D*W*W)+v*v-4*D*eps)/2)
    kappa_min=(root_real-v)/(2*D)
    Hmax=iv.exp(-g*kappa_min);delay_max=iv.exp(eps*tau)
    denominator=1-delay_max*Hmax
    if denominator.a<=0:raise ValueError('No renewal denominator bound')
    A=j/(iv.sqrt(D)*denominator)
    EA=delay_max*A
    unit=(j*(1+2*Hmax)/iv.sqrt(D)+EA*(1+Hmax))/iv.sqrt(W)
    linear=(j*g/v+EA*g/iv.sqrt(W)+j/W
        +(j*v*(1+2*Hmax)/iv.sqrt(D)+EA*v*(1+Hmax))/(W*iv.sqrt(W)))

    def exponential(lam):
        rate=D*lam*lam+v*lam
        if W.a<=rate.b:raise ValueError('Tail radius below a resolvent resonance')
        ratio=W/(W-rate);Hlam=iv.exp(-lam*g)
        return ratio*(j*lam*occupation(lam,c)
            +(j*(1+2*Hmax)/iv.sqrt(D)+EA*(Hlam+Hmax))/iv.sqrt(W)
            +j*lam*Hlam/W)

    ek,e2k=exponential(k),exponential(2*k)
    age_ratio=W/(W-r)
    call_active=q/(r*k*S)*(k*linear+ek+unit)
    call_direct=abs(j*(c['reset_value_b']*c['missing']/r-q/r*tau)/S)
    call_age=A/S*(abs(c['reset_value'])*(delay_max+c['delta'])*age_ratio
                  +(1+delay_max)*abs(c['intervention']))/iv.sqrt(W)
    risk_active=c['amplitude']*(2*ek+e2k)
    risk_direct=abs(c['amplitude_b']*j*(2*occupation(k,c)-occupation(2*k,c))
                    +j*c['risk_reset_b']*c['missing']/r)
    risk_age=A*c['risk_reset']*(delay_max+c['delta'])*age_ratio/iv.sqrt(W)
    call=call_active+call_direct+call_age;risk=risk_active+risk_direct+risk_age
    gain=c['coefficient']*(c['gc']*call+c['gr']*risk)/W
    return dict(gain=gain,kappa_lower=kappa_min,Hmax=Hmax,delay_max=delay_max,
        renewal_denominator_lower=denominator,flow_sqrt_coefficient=A,
        call=call,risk=risk,call_active=call_active,call_direct=call_direct,
        call_age_flow=call_age,risk_active=risk_active,risk_direct=risk_direct,risk_age_flow=risk_age)


def pole(boundary,index=1):
    """Outward interval for the exact nonzero renewal pole s_index."""
    c=constants(boundary);g,v,D,tau=(c[n] for n in ['g','v','D','tau'])
    A=g+tau*v;B=8*iv.pi*index*tau*D
    magnitude=iv.sqrt(A**4+B*B)
    root_real=iv.sqrt((magnitude+A*A)/2)
    kappa_real=B*B/(4*tau*D*(root_real+A)*(magnitude+A*A))
    return iv.mpc(-g*kappa_real/tau,2*iv.pi*index*(1-g/root_real)/tau)


def corridor_renewal_strip():
    c=constants('-.45');v,D,tau=(c[n] for n in ['v','D','tau'])
    Amin=real('.25')+tau*v
    B=8*iv.pi*tau*D
    # Lower bound on g(2u+A)/sqrt(A^4+B^2), uniform g in [.25,.65].
    monotonic_ratio=3*(1-tau*v/Amin)/iv.sqrt(1+(B/Amin**2)**2)
    assert monotonic_ratio.a>1
    rightmost=pole('-.45')
    cutoff=v*v/(4*D)
    assert rightmost.real.b<-cutoff.b
    return dict(gap_interval=['.25','.65'],monotonicity_ratio_lower_enclosure=str(monotonic_ratio),
                rightmost_nonzero_renewal_pole=str(rightmost),
                brownian_cut_endpoint=str(-cutoff),open_analytic_strip='Re(s)>-2 after cancelling the mass zero mode')


def cover(boundary,decay='.05',endpoint=101,threshold='.8',maximum_depth=30):
    target=real(threshold);pending=[(0.,float(endpoint),0)];accepted=[];evaluations=0
    while pending:
        low,high,depth=pending.pop();evaluations+=1
        try:
            gain=abs(loop_interval([low,high],boundary,decay));passed=bool(gain.b<target.a)
        except (UnresolvedInterval,ZeroDivisionError,ValueError):gain=None;passed=False
        if passed:
            accepted.append(dict(low=low,high=high,depth=depth,gain_enclosure=str(gain),upper_display=float(gain.b)))
        else:
            if depth>=maximum_depth:raise ArithmeticError('Uncertified shifted interval '+str((low,high,gain)))
            middle=(low+high)/2
            pending.append((middle,high,depth+1));pending.append((low,middle,depth+1))
    accepted.sort(key=lambda x:x['low'])
    assert accepted[0]['low']==0 and accepted[-1]['high']==endpoint
    assert all(a['high']==b['low'] for a,b in zip(accepted,accepted[1:]))
    return dict(accepted=accepted,evaluations=evaluations,certified_threshold=threshold,
                maximum_display_upper=max(x['upper_display'] for x in accepted))


def main():
    began=time.perf_counter();renewal=corridor_renewal_strip();branches=[]
    for bracket in [['-.348600275','-.348600274'],['-.076219943','-.076219942']]:
        tail=tail_bound(bracket);assert tail['gain'].b<real('.8').a
        compact=cover(bracket)
        branches.append(dict(boundary_interval=bracket,first_renewal_pole=str(pole(bracket)),
            tail={k:str(v) for k,v in tail.items()},line_cover=compact))
        print(json.dumps(dict(boundary=bracket,line_intervals=len(compact['accepted']),
            line_max_upper=compact['maximum_display_upper'],tail_upper=float(tail['gain'].b))),flush=True)
    result=dict(schema='hcsn.shifted-half-plane-boundary-margin.v1',success=True,
        scope='Exact nonzero renewal pole formula and outward scalar boundary small gain on Re(s)>=-.05; exponentially weighted L2 input/output bound. Not a nonlinear or full-law state-space stability theorem.',
        decay='.05',threshold='.8',tail_radius=100,line_endpoint=101,
        renewal_strip=renewal,branches=branches,runtime_seconds=time.perf_counter()-began,
        source_sha256={name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest()
            for name in ['shifted_margin.py','verified_small_gain.py']})
    (ROOT/'SHIFTED_MARGIN_RESULTS.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(dict(success=True,runtime_seconds=result['runtime_seconds'])),flush=True)


if __name__=='__main__':main()
