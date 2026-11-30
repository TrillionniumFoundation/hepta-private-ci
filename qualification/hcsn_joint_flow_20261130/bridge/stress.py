"""Preregistered numerical fixtures for the two-cell bridge log-tail reference."""
import json
import math
import mpmath as mp
import numpy as np
from scipy.integrate import quad
from bridge import bridge
from bridge_tail import log_hit,log_hit_enclosure,sensitivity


def spectral_log(a,b,rho,dps=65):
    """Independent high-precision Bessel calculation with an absolute series-tail majorant."""
    with mp.workdps(dps):
        a,b=[list(map(lambda x:mp.mpf(str(x)),pair)) for pair in (a,b)]
        if not isinstance(rho,mp.mpf):
            rho=mp.mpf(str(rho))
        alpha=mp.acos(-rho)
        h=mp.pi/alpha
        def polar(x):
            w=(x[0]-rho*x[1])/mp.sqrt(1-rho*rho)
            return mp.sqrt(w*w+x[1]*x[1]),mp.atan2(x[1],w)
        r,t=polar(a); s,u=polar(b)
        z=r*s
        factor=4*h*mp.exp(-z*mp.cos(t-u))
        scale=mp.exp(max(-2*a[0]*b[0],-2*a[1]*b[1]))
        tol=scale*mp.mpf('1e-22')
        total=mp.mpf(0)
        for n in range(1,3001):
            nu=n*h
            total+=mp.besseli(nu,z)*mp.sin(nu*t)*mp.sin(nu*u)
            nu+=h
            ratio=(z/(2*(nu+1)))**h
            if ratio<.8:
                major=(factor*(z/2)**nu/mp.gamma(nu+1)
                       *mp.exp(z*z/(4*(nu+1)))/(1-ratio))
                if major<tol:
                    return mp.log(1-factor*total)
        raise ArithmeticError("Independent spectrum exceeded mode limit")


def perfectly_common(left,right):
    # The smaller of two linear mean margins is a piecewise linear margin.
    d0=left[0]-left[1]
    d1=right[0]-right[1]
    if d0*d1>=0:
        return math.exp(-2*min(left)*min(right))
    u=d0/(d0-d1)
    mean=(1-u)*left[0]+u*right[0]
    var=u*(1-u)
    def func(m):
        density=math.exp(-(m-mean)**2/(2*var))/math.sqrt(2*math.pi*var)
        return density*(-math.expm1(-2*min(left)*m/u))*(-math.expm1(-2*m*min(right)/(1-u)))
    return 1-quad(func,0,np.inf,epsabs=1e-13)[0]


def antithetic_symmetric(d):
    return 2*sum((-1)**(k-1)*math.exp(-2*k*k*d*d) for k in range(1,64))


def independent_tail(a,b):
    logs=-2*np.asarray(a)*np.asarray(b)
    scale=max(logs)
    return scale+math.log(sum(np.exp(logs-scale))-math.exp(sum(logs)-scale))


def direction_comparison(a,b,rho):
    s,grad=bridge(a,b,rho)
    exact=-grad*np.r_[a,b,1-rho*rho]/(1-s)
    approx=sensitivity(a,b,rho)
    return max(abs(np.array([x['value'] for x in approx])-exact))


def symmetric_limit_coefficient(left, right):
    # At common-start/common-end margins only odd modes survive.
    with mp.workdps(45):
        z=mp.mpf(str(left))*mp.mpf(str(right))
        summand=lambda n: mp.besseli(n,z)+n*mp.diff(lambda v: mp.besseli(v,z),n)
        return float(-4*mp.sqrt(2)/mp.pi*mp.exp(-z)
                     *mp.fsum(summand(n) for n in range(1,50,2)))


def main():
    overlaps=[]
    for a,b in [([.45,.8],[.7,.55]),([.65,.52],[.45,1.1]),([1.3,.4],[.7,.84])]:
        for rho in [-.73,-.5,0.,.42,.77]:
            value=math.exp(log_hit(a,b,rho)['log_hit'])
            exact=1-bridge(a,b,rho)[0]
            overlaps.append([abs(value-exact),direction_comparison(a,b,rho)])
    tails=[]
    for a,b,rho in [([4.5,6],[5,6],0.),([5,4.7],[5.1,4.9],.57),
                       ([8,8],[8,8],.65),([20,20],[20,20],0.)]:
        ans=log_hit(a,b,rho)
        deriv=sensitivity(a,b,rho)
        if rho==0:
            ref=independent_tail(a,b)
            pvals=np.exp(-2*np.asarray(a)*np.asarray(b)-ref)
            other=np.exp(-2*np.asarray(a)*np.asarray(b))
            grad2=-2*np.asarray(a)*np.asarray(b)*pvals*(1-other[::-1])
            independent_error=float(np.max(abs(np.array([row['value'] for row in deriv[:4]])
                                                      -np.tile(grad2,2))))
            derivative_error=None
            source='one-dimensional independent bridges'
        else:
            ref=float(spectral_log(a,b,rho,dps=105))
            z=math.atanh(rho)
            h=1e-5
            exact_slope=float((spectral_log(a,b,math.tanh(z+h),105)
                               -spectral_log(a,b,math.tanh(z-h),105))/(2*h))
            derivative_error=abs(exact_slope-deriv[4]['value'])
            independent_error=None
            source='105-decimal Bessel eigenfunction expansion'
        enclosure=log_hit_enclosure(a,b,rho)
        assert enclosure['low_log']-1e-12<=ref<=enclosure['high_log']+1e-12
        tails.append(dict(left=a,right=b,rho=rho,**ans,enclosure=enclosure,reference=source,delta_log=ans['log_hit']-ref,
                          gradients=deriv,endpoint_reference_maxerr=independent_error,
                          correlation_reference_err=derivative_error))
    limits=[]
    for a,b,sign in [([.8,.8],[.8,.8],-1),([.8,.8],[.8,.8],1),
                       ([.45,.8],[.7,.55],1)]:
        limit=perfectly_common(a,b) if sign>0 else antithetic_symmetric(a[0])
        for eps in ([1e-2,1e-4,1e-6] if sign<0 else [1e-2,1e-4,1e-6,1e-8]):
            rho=sign*(1-eps)
            ans=log_hit(a,b,rho)
            deriv=sensitivity(a,b,rho)[4]
            enclosure=log_hit_enclosure(a,b,rho)
            assert enclosure['low_log']-1e-9<=ans['log_hit']<=enclosure['high_log']+1e-9
            limits.append(dict(left=a,right=b,rho=rho,**ans,enclosure=enclosure,
                               hit=math.exp(ans['log_hit']),singular_limit=limit,
                               distance=abs(math.exp(ans['log_hit'])-limit),fisher_slope=deriv))
    coefficient=symmetric_limit_coefficient(.8,.8)
    measured=(limits[6]["hit"]-limits[6]["singular_limit"])/math.sqrt(1-limits[6]["rho"])
    assert abs(coefficient-measured)<1e-4
    failure_cases=[]
    for a,b,rho in [([1,1],[1,1],-1+1e-10),([.1,.4],[.5,.6],1.0),
                    ([0,.4],[.5,.6],.4),([.4,.1],[.6,.5],-.999999999)]:
        try:
            log_hit(a,b,rho)
        except (ValueError,ArithmeticError) as exc:
            failure_cases.append(dict(left=a,right=b,rho=rho,reason=str(exc)))
        else:
            raise AssertionError("Expected explicit out-of-domain flag")
    assert max(row[0] for row in overlaps)<5e-11
    assert max(row[1] for row in overlaps)<2e-7
    assert max(abs(row['delta_log']) for row in tails)<3e-11
    print(json.dumps(dict(overlap_comparisons=len(overlaps),
                          overlap_hit_max=max(x[0] for x in overlaps),
                          overlap_gradient_max=max(x[1] for x in overlaps),
                          tail_cases=tails,limit_cases=limits,rejected_cases=failure_cases,
                          common_sqrt_coefficient=coefficient,common_sqrt_observed=measured),indent=2))


if __name__=='__main__':
    main()
