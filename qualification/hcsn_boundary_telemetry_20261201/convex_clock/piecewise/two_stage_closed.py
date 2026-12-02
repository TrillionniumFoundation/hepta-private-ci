"""Stable two-stage event density and analytic score, with independent checks.

The density has an elementary Gaussian-moment closed form. Very close reflected
arguments use a four-node positive divided difference, and negative moment tails
use a convergent continued fraction. Right censoring stays in piecewise.py.
"""
import argparse
import json
import platform
from math import exp, expm1, isfinite, log, log1p, pi, sqrt
from pathlib import Path
from time import perf_counter, process_time

import mpmath as mp
import numpy as np
import scipy
from scipy.special import erfcx, log_ndtr

from piecewise import two_stage

LOG_NORMAL = .5*log(2*pi)
NODES, WEIGHTS = np.polynomial.legendre.leggauss(4)
LOG_WEIGHTS = tuple(map(log, WEIGHTS))


def logadd(a, b):
    hi, lo = max(a,b), min(a,b)
    return hi + log1p(exp(lo-hi))


def logsum(values):
    largest = max(values)
    return largest + log(sum(exp(x-largest) for x in values))


def moments(z):
    """log H_n(z) and log[phi(z) H_n(z)], n=1,2,3, H_n>0."""
    logphi = -.5*z*z-LOG_NORMAL
    if z >= 0:
        m0 = float(log_ndtr(z))
        if z == 0:
            m1, m2, m3 = logphi, m0, log(2)+logphi
        else:
            lz = log(z)
            m1 = logadd(logphi,lz+m0)
            m2 = logadd(lz+m1,m0)
            m3 = logadd(lz+m2,log(2)+m1)
        normalized = (m1,m2,m3)
        return tuple(x-logphi for x in normalized), normalized
    x = -z
    base = sqrt(pi/2)*float(erfcx(x/sqrt(2)))
    if x < 4:
        h1 = 1-x*base
        h2 = base-x*h1
        h3 = 2*h1-x*h2
        result = tuple(map(log,(h1,h2,h3)))
    else:
        # r_n=H_n/H_(n-1)=n/(x+r_(n+1)); positivity gives a finite tail bracket.
        for depth in (16,32,64,128,256):
            low,high = 0.,(depth+1)/x
            ratios = {}
            for n in range(depth,0,-1):
                low,high = n/(x+high),n/(x+low)
                if n <= 3:
                    ratios[n] = (low,high)
            if max((hi-lo)/lo for lo,hi in ratios.values()) < 2e-15:
                break
        else:
            raise ArithmeticError('Moment continued fraction did not converge.')
        result=[]
        value=log(base)
        for n in (1,2,3):
            value+=log(.5*sum(ratios[n]))
            result.append(value)
        result=tuple(result)
    return result,tuple(v+logphi for v in result)


def relative_moment(z, values, order, zp, plus, delta_z=None):
    """log H_order(z)-log H_1(zp); retain a known sub-ULP argument offset."""
    if z >= 0 and zp >= 0:
        difference=z-zp if delta_z is None else delta_z
        return .5*difference*(z+zp)+values[1][order-1]-plus[1][0]
    return values[0][order-1]-plus[0][0]


def zeroth_over_first(z, values):
    """H_0/H_1 without subtracting large Gaussian exponents."""
    if z >= 0:
        return exp(float(log_ndtr(z))-values[1][0])
    logh0=log(sqrt(pi/2)*float(erfcx(-z/sqrt(2))))
    return exp(logh0-values[0][0])


def closed_event(theta, times=(.35,.8), sigmas=(.8,1.1)):
    """Return log event density and its exact-score formula in (u,mu1,mu2)."""
    u,mu1,mu2 = map(float,theta)
    h1,h2 = map(float,times)
    sigma1,sigma2 = map(float,sigmas)
    if not all(map(isfinite,(u,mu1,mu2,h1,h2,sigma1,sigma2))) or min(u,h1,h2,sigma1,sigma2) <= 0:
        raise ValueError('Require finite parameters and positive margin, times and noise.')
    v1,v2=sigma1*sigma1*h1,sigma2*sigma2*h2
    total=v1+v2
    if not isfinite(total) or min(v1,v2) <= 0:
        raise ValueError('Stage variances must fit positive finite float64 values.')
    variance=v1*(v2/total)
    if variance <= 0:
        raise ValueError('The conditional variance underflows float64.')
    s=sqrt(variance)
    cu=(v2/total)/s
    center=((v2/total)*(mu1*h1)-(v1/total)*(mu2*h2))/s
    half=cu*u
    zp,zm=center+half,center-half
    plus,minus=moments(zp),moments(zm)
    loga=(-(u+mu1*h1+mu2*h2)**2/(2*total)-.5*log(total)-LOG_NORMAL
          +log(s)+plus[1][0]-log(h2))
    if half*(1+abs(center)) <= 1e-3:
        # Integrate H_1'=H_2 over a tiny interval using a positive divided difference.
        second,third,center_offsets=[],[],[]
        for node,weight in zip(NODES,LOG_WEIGHTS):
            z=center+half*node
            at=moments(z)
            difference=half*(node-1)
            second.append(weight+relative_moment(z,at,2,zp,plus,difference))
            third.append(weight+relative_moment(z,at,3,zp,plus,difference))
            if zp >= 0:
                # H_3=z*H_2+2*H_1 gives the small residual directly,
                # even when center+half*node rounds to center+half.
                ratios=at[1] if z >= 0 else at[0]
                center_offsets.append(difference+2*exp(ratios[0]-ratios[1]))
        logsecond=logsum(second)
        loggap=log(half)+logsecond
        rcenter=exp(logsum(third)-logsecond)
        rhalf=exp(logadd(relative_moment(zp,plus,2,zp,plus),
                        relative_moment(zm,minus,2,zp,plus,-2*half))-loggap)
        if zp >= 0:
            center_offset=sum(exp(w-logsecond)*r for w,r in zip(second,center_offsets))
            half_offset=rhalf-zp
    else:
        if zm >= 0:
            ratios=tuple(-2*center*half+minus[1][j]-plus[1][j] for j in (0,1))
        else:
            ratios=tuple(minus[0][j]-plus[0][j] for j in (0,1))
        if max(ratios) >= 0:
            raise ArithmeticError('Positive reflected ratio requires closer divided differences.')
        gap1,gap2=(log(-expm1(r)) for r in ratios)
        loggap=gap1
        if zp >= 0:
            # H_2=z*H_1+H_0. Cancel the common z_plus contribution
            # algebraically, before it can erase the score as v1 tends to zero.
            reflected=exp(ratios[0])
            gap=-expm1(ratios[0])
            qplus=zeroth_over_first(zp,plus)
            qminus=zeroth_over_first(zm,minus)
            center_offset=(2*half*reflected+qplus-reflected*qminus)/gap
            half_offset=(2*center*reflected+qplus+reflected*qminus)/gap
        else:
            log21=relative_moment(zp,plus,2,zp,plus)
            rcenter=exp(log21+gap2-gap1)
            rhalf=exp(log21+log1p(exp(ratios[1]))-gap1)
    if zp >= 0:
        baseline=(u+mu1*h1+mu2*h2)/total
        gradient=np.array([-baseline+cu*half_offset,
                           h1*(-baseline+cu*center_offset),
                           -h2*baseline-(v1/total)*h2/s*center_offset])
        return loga+loggap,gradient
    mplus=u+mu1*h1
    gradient=np.array([-mplus/v1+cu*rhalf,
                       -mplus/(sigma1*sigma1)+h1*cu*rcenter,
                       -mu2*h2/(sigma2*sigma2)-(v1/total)*h2/s*rcenter])
    return loga+loggap,gradient


def reference_mp(theta,times,sigmas):
    """120-digit original reflected terms and separately differentiated moments."""
    with mp.workdps(120):
        u,mu1,mu2=map(mp.mpf,theta)
        h1,h2=map(mp.mpf,times)
        sig1,sig2=map(mp.mpf,sigmas)
        v1,v2=sig1**2*h1,sig2**2*h2
        total=v1+v2
        s=mp.sqrt(v1*v2/total)
        n=-mu2*h2
        def piece(m):
            a=(v2*m+v1*n)/total
            phi=mp.exp(-a*a/(2*s*s))/mp.sqrt(2*mp.pi)
            cdf=mp.erfc(-a/(s*mp.sqrt(2)))/2
            moment=a*cdf+s*phi
            product=mp.exp(-(m-n)**2/(2*total))/mp.sqrt(2*mp.pi*total)
            value=product*moment
            dm=value*(-(m-n)/total+(v2/total)*cdf/moment)
            dn=value*((m-n)/total+(v1/total)*cdf/moment)
            return value,dm,dn
        a,am,an=piece(u+mu1*h1)
        b,bm,bn=piece(-u+mu1*h1)
        reflection=mp.exp(-2*u*mu1/(sig1*sig1))
        numerator=a-reflection*b
        derivative=(am+reflection*bm+2*mu1/(sig1*sig1)*reflection*b,
                    h1*(am-reflection*bm)+2*u/(sig1*sig1)*reflection*b,
                    -h2*(an-reflection*bn))
        return float(mp.log(numerator/h2)),np.array([float(d/numerator) for d in derivative])


def stress_cases():
    rng=np.random.default_rng(202612017)
    cases=[]
    for _ in range(24):
        cases.append(dict(group='general',theta=[float(rng.uniform(.02,2)),*map(float,rng.uniform(-3,3,2))],
                          times=list(map(float,rng.uniform(.05,2,2))),
                          sigmas=list(map(float,rng.uniform(.3,1.5,2)))))
    for u in (1e-2,1e-6,1e-10,1e-14,1e-40):
        for drifts in ((-.3,.5),(12.,-8.),(-12.,8.)):
            cases.append(dict(group='near_wall',theta=[u,*drifts],times=[.35,.8],sigmas=[.8,1.1]))
    for h in (1e-2,1e-6,1e-10,1e-14):
        cases.append(dict(group='short_second_stage',theta=[.8,-.3,.5],times=[.35,h],sigmas=[.8,1.1]))
    for h in (1e-4,1e-8,1e-12,1e-14,1e-16,1e-20):
        cases.append(dict(group='short_first_stage',theta=[.8,-.3,.5],times=[h,.8],sigmas=[.8,1.1]))
    for sigma1 in (1e-2,1e-4,1e-6,1e-8,1e-10):
        cases.append(dict(group='low_first_stage_noise',theta=[.8,-.3,.5],times=[.35,.8],sigmas=[sigma1,1.1]))
    for u in (1e-14,1e-20,1e-30):
        for sigma1 in (1e-4,1e-6,1e-8,1e-10):
            cases.append(dict(group='low_noise_near_wall',theta=[u,.3,.5],times=[.35,.8],sigmas=[sigma1,1.1]))
    for first,second in ((50,50),(-50,-50),(50,-50),(-50,50),(200,200),(-200,-200),(200,-200),(-200,200)):
        cases.append(dict(group='strong_drift',theta=[.8,first,second],times=[.35,.8],sigmas=[.5,.9]))
    rows=[]
    for case in cases:
        value,gradient=closed_event(case['theta'],case['times'],case['sigmas'])
        exact,score=reference_mp(case['theta'],case['times'],case['sigmas'])
        logerror=abs(value-exact)
        graderror=float(np.max(abs(gradient-score)/np.maximum(1,abs(score))))
        if logerror>2e-8 or graderror>2e-8:
            raise AssertionError(f'Closed density/score precision failed: {case}, {logerror}, {graderror}')
        rows.append(dict(**case,log_density=value,score=gradient.tolist(),log_density_abs_error=logerror,
                         scaled_score_error=graderror,density_underflows_float64=bool(value<log(np.nextafter(0.,1.)))))
    return rows


def quad_checks():
    rng=np.random.default_rng(202612018)
    rows=[]
    for _ in range(24):
        theta=np.r_[rng.uniform(.2,1.5),rng.uniform(-1.2,1.2,2)]
        value,gradient=closed_event(theta)
        density,derivative,error=two_stage(theta,'event')
        logerror=abs(value-log(density))
        graderror=float(np.max(abs(gradient-derivative/density)))
        if max(logerror,graderror)>1e-8:
            raise AssertionError('Independent positive-kernel quadrature disagrees.')
        rows.append(dict(theta=theta.tolist(),log_density_abs_error=logerror,
                         score_max_abs_error=graderror,quadrature_error_estimate=error))
    return rows


def timing():
    rng=np.random.default_rng(202612019)
    points=np.column_stack((rng.uniform(.2,1.5,64),rng.uniform(-1.2,1.2,(64,2))))
    def analytic():
        return [closed_event(x) for x in points]
    def quadrature():
        result=[]
        for x in points:
            density,derivative,_=two_stage(x,'event')
            result.append((log(density),derivative/density))
        return result
    methods={'closed':analytic,'quadrature':quadrature}
    for method in methods.values():
        method()
    measurements=[]
    for repeat in range(7):
        order=rng.permutation(list(methods))
        row={'repeat':repeat,'order':list(order)}
        for name in order:
            cpu_start=process_time()
            start=perf_counter()
            out=methods[name]()
            row[name+'_seconds']=perf_counter()-start
            row[name+'_process_seconds']=process_time()-cpu_start
            row[name+'_checksum']=float(sum(x[0]+x[1].sum() for x in out))
        row['speedup']=row['quadrature_seconds']/row['closed_seconds']
        measurements.append(row)
    return dict(queries_per_batch=64,repetitions=7,warmup_batches_each=1,
                measured_operation='scalar float64 log event density and all three analytic scores',
                median_closed_seconds=float(np.median([r['closed_seconds'] for r in measurements])),
                median_quadrature_seconds=float(np.median([r['quadrature_seconds'] for r in measurements])),
                median_paired_speedup=float(np.median([r['speedup'] for r in measurements])),rows=measurements)


def environment():
    cpuinfo=Path('/proc/cpuinfo')
    model=next((s.split(':',1)[1].strip() for s in cpuinfo.read_text().splitlines()
                if s.startswith('model name')),None) if cpuinfo.exists() else platform.processor()
    quota=Path('/sys/fs/cgroup/cpu.max')
    return dict(platform=platform.platform(),python=platform.python_version(),
                numpy=np.__version__,scipy=scipy.__version__,mpmath=mp.__version__,cpu_model=model,
                cpu_quota=quota.read_text().strip() if quota.exists() else None)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',type=Path,default=Path(__file__).with_name('two_stage_closed_results.json'))
    args=parser.parse_args()
    result=dict(scope='two known drift stages; event density and scores only; censoring remains quadrature',
                environment=environment(),
                reference_precision_digits=120,near_divided_difference_threshold=1e-3,
                near_divided_difference_nodes=4,stress=stress_cases(),quadrature=quad_checks(),timing=timing())
    args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(json.dumps(dict(output=str(args.output),stress_cases=len(result['stress']),
                         max_log_density_error=max(x['log_density_abs_error'] for x in result['stress']),
                         max_scaled_score_error=max(x['scaled_score_error'] for x in result['stress']),
                         timing=result['timing']),indent=2))
