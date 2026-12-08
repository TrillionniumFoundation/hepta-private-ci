"""Outward interval certificate for two half-line full-law feedback branches.

The certificate covers a continuous frequency interval by rectangular
complex interval arithmetic and the entire remaining right half-plane by
an analytical tail bound. It does not infer nonlinear or unweighted full-
law exponential stability from the boundary transfer function.
"""
import hashlib
import json
from pathlib import Path
import time

import mpmath as mp

iv = mp.iv
iv.dps = 50
mp.mp.dps = 80


class UnresolvedInterval(ArithmeticError):
    pass


def real(value):
    return iv.mpf(value)


def entire_divided(z, order=1):
    """E1=(1-exp(-z))/z, E2=(exp(-z)-1+z)/z^2, including zero.

    The finite Taylor polynomial has an explicit complex-disc remainder,
    enclosed by a rectangle. All polynomial and remainder operations use
    outward interval arithmetic.
    """
    if not hasattr(z,'_mpci_'):
        z = iv.mpc(z)
    radius = abs(z).b
    if radius <= 1:
        degree = 24
        result = iv.mpc(1/iv.factorial(degree+order))
        for n in range(degree-1,-1,-1):
            result = -z*result+1/iv.factorial(n+order)
        remainder = iv.exp(radius)*radius**(degree+1)/iv.factorial(degree+order+1)
        error = iv.mpf([-remainder.b,remainder.b])
        return result+iv.mpc(error,error)
    if abs(z).a <= 0:
        raise UnresolvedInterval("Divided difference rectangle contains zero")
    if order == 1:
        return -iv.expm1(-z)/z
    if order == 2:
        return (iv.expm1(-z)+z)/(z*z)
    raise ValueError("Only E1 and E2 are used")


def constants(boundary):
    b = real(boundary)
    v,D,r,q,a,tau = map(real,['.5','.03125','.5','1','.2','.1'])
    alpha,span,gc,gr = map(real,['1.5','.4','.7','14.5'])
    g = a-b
    k = 2*r/(iv.sqrt(v*v+4*D*r)+v)
    delta = iv.exp(-r*tau)
    missing = -iv.expm1(-r*tau)
    H = iv.exp(-k*g)
    psi = 2*H-H*H
    psi_b = 2*k*H*(1-H)
    amplitude = missing/(1-delta*psi)
    amplitude_b = missing*delta*psi_b/(1-delta*psi)**2
    j = 1/(tau+g/v)
    scale = q/(r*k)*(2*k+iv.expm1(-2*k))
    intervention = q/r*(b+D*k/r)
    reset_value = intervention+q/(r*k)*(k*g+iv.expm1(-k*g))
    reset_value_b = q*H/r
    risk_reset = amplitude*psi
    risk_reset_b = amplitude_b*psi+amplitude*psi_b
    u = (b+real('.45'))/span
    coefficient = alpha*span*u*(1-u)
    return locals()


def occupation(lam,c):
    return -iv.expm1(-lam*c['g'])/(c['D']*lam*lam+c['v']*lam)


def imaginary_root(frequency,c):
    """Principal sqrt(v^2+4 D i omega), with no complex sqrt black box."""
    omega = real(frequency)
    a = c['v']**2
    b = 4*c['D']*omega
    realpart = iv.sqrt((iv.sqrt(a*a+b*b)+a)/2)
    imagpart = b/(2*realpart)
    return iv.mpc(realpart,imagpart)


def interval_response(frequency,boundary):
    c = constants(boundary)
    v,D,r,q,g,tau,k,j,scale = (c[n] for n in ['v','D','r','q','g','tau','k','j','scale'])
    s = iv.mpc(0,real(frequency))
    root = imaginary_root(frequency,c)
    d = 2/(root+v)
    kz = s*d
    w = kz*g
    Hz = iv.exp(-w)
    E,E2 = entire_divided(w,1),entire_divided(w,2)
    renewal_length = tau+g*d
    flow = j*d/(renewal_length*entire_divided(s*renewal_length,1))
    delay = iv.exp(-s*tau)
    unit = (g*d*E,d*Hz,g*d*d*E)
    linear = (g*D*d*d+v*g*g*d*d*E2,
              D*d*d+v*g*d*d*E,
              D*g*d*d/v+D*g*d**3+v*g*g*d**3*E2)

    def exponential(lam):
        divided = g*entire_divided((kz-lam)*g,1)
        Hlam = iv.exp(-lam*g)
        denominator = D*(kz+lam)+v
        return (Hlam*divided/denominator,
                Hlam*(iv.exp(-(kz-lam)*g)-lam*divided)/denominator,
                ((D*lam+v)*Hlam*divided-D*(1-Hlam))
                /((D*kz+v)*(D*lam+v)*denominator))

    def active(triple):
        value,derivative,occupation_derivative = triple
        return -s*j*occupation_derivative+delay*flow*value-j*derivative

    ek,e2k = exponential(k),exponential(2*k)
    call = q/(r*k*scale)*(k*active(linear)+active(ek)-active(unit))
    risk = c['amplitude']*(2*active(ek)-active(e2k))
    discounted_age = (c['delta']-iv.exp(-s*tau))/(s-r)
    age_mass = tau*entire_divided(s*tau,1)
    call += (j*(c['reset_value_b']*c['missing']/r-q/r*tau)
             +flow*(c['reset_value']*discounted_age-c['intervention']*age_mass))/scale
    risk += c['amplitude_b']*j*(2*occupation(k,c)-occupation(2*k,c))
    risk += j*c['risk_reset_b']*c['missing']/r+flow*c['risk_reset']*discounted_age
    return flow,call,risk


def loop_interval(frequency,boundary):
    c = constants(boundary)
    _,call,risk = interval_response(frequency,boundary)
    return c['coefficient']*(-c['gc']*call+c['gr']*risk)/(c['alpha']+iv.mpc(0,real(frequency)))


def stationary_residual(boundary):
    """Exact-decimal d_*(b)-(-4.185) from the occupation formula."""
    c=constants(boundary)
    v,D,r,q,g,k,j,S = (c[n] for n in ['v','D','r','q','g','k','j','scale'])
    ay = g*g/(2*v)+D*g/v**2
    call = j/S*(q/(r*k)*(k*ay+occupation(k,c)-g/v)
                +c['reset_value']*c['missing']/r-c['intervention']*c['tau'])
    risk = j*c['amplitude']*(2*occupation(k,c)-occupation(2*k,c)+c['psi']*c['missing']/r)
    return iv.log(c['u'])-iv.log(1-c['u'])+c['gc']*call-c['gr']*risk+real('4.185')


def tail_bound(boundary,frequency=100):
    """Bounds |B(s)| for every Re(s)>=0 and |s|>=frequency.

    Positive real resonances of the uncancelled backward formulas are
    excluded from this tail by W>max(r,c_2k). Their exact divided limits
    are used in the low-frequency certificate instead.
    """
    c=constants(boundary)
    W=real(frequency)
    v,D,r,q,g,k,j,S = (c[n] for n in ['v','D','r','q','g','k','j','scale'])
    root=imaginary_root(frequency,c)
    lower_real_kappa=(root.real-v)/(2*D)
    Hmax=iv.exp(-g*lower_real_kappa)
    denom=1-Hmax
    if denom.a<=0: raise ValueError("Unresolved renewal tail denominator")
    A=j/(iv.sqrt(D)*denom)
    one_plus=1+Hmax
    unit=j*(1+2*Hmax)/(iv.sqrt(D)*iv.sqrt(W))+A*one_plus/iv.sqrt(W)
    linear=(j*g/v+A*g/iv.sqrt(W)+j/W
            +(j*v*(1+2*Hmax)/iv.sqrt(D)+A*v*one_plus)/(W*iv.sqrt(W)))

    def exponential(lam):
        rate=D*lam*lam+v*lam
        if W.a<=rate.b: raise ValueError("Tail starts below a resolvent resonance")
        ratio=W/(W-rate)
        Hlam=iv.exp(-lam*g)
        return ratio*(j*lam*occupation(lam,c)
            +(j*(1+2*Hmax)/iv.sqrt(D)+A*(Hlam+Hmax))/iv.sqrt(W)
            +j*lam*Hlam/W)

    ek,e2k=exponential(k),exponential(2*k)
    age_ratio=W/(W-r)
    call_active=q/(r*k*S)*(k*linear+ek+unit)
    call_direct=abs(j*(c['reset_value_b']*c['missing']/r-q/r*c['tau'])/S)
    call_age_flow=A/S*(abs(c['reset_value'])*(1+c['delta'])*age_ratio+2*abs(c['intervention']))/iv.sqrt(W)
    call=call_active+call_direct+call_age_flow
    risk_active=c['amplitude']*(2*ek+e2k)
    risk_direct=c['amplitude_b']*j*(2*occupation(k,c)-occupation(2*k,c))+j*c['risk_reset_b']*c['missing']/r
    risk_age_flow=A*c['risk_reset']*(1+c['delta'])*age_ratio/iv.sqrt(W)
    risk=risk_active+risk_direct+risk_age_flow
    gain=c['coefficient']*(c['gc']*call+c['gr']*risk)/W
    return dict(gain=gain,Hmax=Hmax,flow_sqrt_coefficient=A,
                call=call,risk=risk,call_active=call_active,call_direct=call_direct,
                call_age_flow=call_age_flow,risk_active=risk_active,
                risk_direct=risk_direct,risk_age_flow=risk_age_flow)


def cover(boundary,endpoint=100,threshold='.7',maximum_depth=30):
    """Every accepted rectangle contains all frequencies in its interval."""
    target=real(threshold)
    pending=[(0.,float(endpoint),0)]
    accepted=[]
    evaluations=0
    while pending:
        low,high,depth=pending.pop()
        evaluations+=1
        try:
            gain=abs(loop_interval([low,high],boundary))
            passed=bool(gain.b<target.a)
        except (UnresolvedInterval,ZeroDivisionError,ValueError):
            gain=None;passed=False
        if passed:
            accepted.append(dict(low=low,high=high,depth=depth,
                gain_enclosure=str(gain),upper_display=float(gain.b)))
        else:
            if depth>=maximum_depth:
                raise ArithmeticError('Uncertified interval '+str((low,high,gain)))
            middle=(low+high)/2
            pending.append((middle,high,depth+1))
            pending.append((low,middle,depth+1))
    accepted.sort(key=lambda row:row['low'])
    assert accepted[0]['low']==0 and accepted[-1]['high']==endpoint
    assert all(left['high']==right['low'] for left,right in zip(accepted,accepted[1:]))
    return dict(accepted=accepted,evaluations=evaluations,
                certified_threshold=threshold,
                maximum_display_upper=max(row['upper_display'] for row in accepted))


def main():
    started=time.perf_counter()
    rows=[]
    for boundary in [['-.348600275','-.348600274'],['-.076219943','-.076219942']]:
        left,right=map(stationary_residual,boundary)
        assert left.b<0 and right.a>0
        origin=loop_interval(0,boundary)
        c=constants(boundary)
        derivative=(1-origin.real)/(c['span']*c['u']*(1-c['u']))
        assert derivative.a>0
        tail=tail_bound(boundary)
        assert tail['gain'].b<1
        tic=time.perf_counter()
        compact=cover(boundary)
        row=dict(boundary_interval=boundary,residual_left=str(left),residual_right=str(right),
                 stationary_derivative=str(derivative),zero_frequency_loop=str(origin),
                 tail={k:str(v) for k,v in tail.items()},compact_cover=compact,
                 runtime_seconds=time.perf_counter()-tic)
        rows.append(row)
        print(json.dumps(dict(boundary=boundary,tail_upper=float(tail['gain'].b),
            intervals=len(compact['accepted']),cover_upper=compact['maximum_display_upper'],
            runtime_seconds=row['runtime_seconds'])),flush=True)
    result=dict(schema='hcsn.halfline-outer-branches-small-gain.v1',
        arithmetic='mpmath outward real/rectangular complex interval arithmetic, 50 digits; exact decimal physical/feedback coefficients; E1/E2 Taylor polynomials with explicit remainder enclosure.',
        scope='Two isolated stationary branches. Strict small gain for the full-law scalar boundary transfer over the closed right half-plane. Excludes right-half-plane zeros of the boundary characteristic; does not itself prove nonlinear Lyapunov or unweighted full-law exponential stability.',
        physical_parameters=dict(drift='-.5',sigma='.25',discount='.5',reward='1',reset='.2',delay='.1',call_reference_length='2'),
        feedback=dict(alpha='1.5',call_gain='.7',risk_gain='14.5',self_link='0',bias='-4.185',lower='-.45',upper='-.05'),
        branches=rows,runtime_seconds=time.perf_counter()-started,
        source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    (Path(__file__).parent/'SMALL_GAIN_RESULTS.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(dict(status='passed',runtime_seconds=result['runtime_seconds']),indent=2),flush=True)


if __name__=='__main__': main()
