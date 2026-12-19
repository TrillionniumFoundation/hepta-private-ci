#!/usr/bin/env python3
"""Frozen signed renewal-risk verification, with independent high precision and quadrature."""
from __future__ import annotations

import argparse
import hashlib
import importlib
import itertools
import json
import math
import platform
import resource
import time
import traceback
import warnings
from pathlib import Path

import mpmath as mp
import numpy as np
import scipy
from scipy.integrate import quad

REFERENCE_SHA = '662be979fdec1eebaef3817ea63d7ba04452bc678d648f31e0adc9e179f2d7f1'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, data):
    Path(path).write_text(json.dumps(data, indent=2, allow_nan=False) + '\n')


def mp_hit(n, v, mu, sigma, b, t):
    distance = n*b-v
    scale = sigma*mp.sqrt(t)
    phi = lambda z: mp.erfc(-z/mp.sqrt(2))/2
    return phi((mu*t-distance)/scale)+mp.exp(2*mu*distance/sigma**2)*phi((-mu*t-distance)/scale)


def mp_tail(k, v, mu, sigma, b, t, s):
    n0 = k+1
    variance = sigma*sigma*t
    distance = n0*b-v-max(mu,mp.mpf(0))*t
    ratio = mp.exp(s-(b*distance+b*b/2)/variance)
    if distance <= 0 or ratio >= 1:
        raise ArithmeticError('High-precision tail bound unavailable')
    return 2*mp.exp(s*n0-distance*distance/(2*variance))/(1-ratio)


def high_precision_counts(risk, report, guard, output):
    mp.mp.dps = 90
    geometries = itertools.product((-.2,.2),(-1.,0.,.8),(.4,.9),(.6,1.3),(.15,1.2))
    for geometry in geometries:
        guard()
        v, mu, sigma, b, t = map(mp.mpf, geometry)
        hits = [mp.mpf(1)]+[mp_hit(n,v,mu,sigma,b,t) for n in range(1,130)]
        probabilities = [hits[n]-hits[n+1] for n in range(129)]
        if any(p < 0 for p in probabilities):
            raise ArithmeticError('Negative high-precision probability')
        for reward, eta in itertools.product((-.6,0.,.6),(0.,1e-12,.7,4.)):
            guard()
            reward_mp, eta_mp = mp.mpf(reward), mp.mpf(eta)
            if eta == 0:
                truth = reward_mp*mp.fsum(hits[1:129])
                tail_error = abs(reward_mp)*mp_tail(128,v,mu,sigma,b,t,mp.mpf(0))
            elif reward == 0:
                truth, tail_error = mp.mpf(0), mp.mpf(0)
            else:
                s = -eta_mp*reward_mp
                partial = mp.fsum(mp.exp(s*n)*p for n,p in enumerate(probabilities))
                truth = -mp.log(partial)/eta_mp
                tail_error = mp.log1p(mp_tail(128,v,mu,sigma,b,t,s)/partial)/eta_mp
            result = risk.count_ce(*geometry,reward,eta,tolerance=1e-11,max_terms=100000)
            error = abs(mp.mpf(result['estimate'])-truth)
            limit = result['truncation_gap_bound']+2e-10*(1+abs(float(truth)))
            passed = bool(error <= limit and tail_error < mp.mpf('1e-40'))
            row = dict(v=geometry[0],mu=geometry[1],sigma=geometry[2],b=geometry[3],t=geometry[4],
                reward=reward,eta=eta,result=result,reference=str(truth),
                reference_tail_error=str(tail_error),absolute_error=float(error),
                acceptance_allowance=limit,passed=passed)
            report['count_cells'].append(row)
            if not passed:
                report['failures'].append(dict(section='count',cell=len(report['count_cells'])-1))
        write(output/'partial.json',report)


def quadrature_joint_moment(v,mu,sigma,b,t,r,q,eta,ledger,guard):
    """Integrate maximum/endpoint density; does not call production joint density."""
    variance = sigma*sigma*t
    log_normalizer = -.5*math.log(2*math.pi*variance)
    per_count = []
    outer_errors = []
    max_inner_error = 0.
    for n in range(33):
        guard()
        def outer(y):
            nonlocal max_inner_error
            ledger['outer_calls'] += 1
            x = y+n*b
            lower = max(v,x) if n==0 else max(n*b,x)
            upper = (n+1)*b
            if lower >= upper:
                return 0.
            log_normal = log_normalizer-(x-v-mu*t)**2/(2*variance)
            payoff = -eta*(r*n+q*y)
            def maximum_density(m):
                ledger['inner_density_calls'] += 1
                factor = 2*m-x-v
                if factor <= 0:
                    return 0.
                log_value = (log_normal+2*(m-v)*(x-m)/variance
                             +math.log(2*factor/variance)+payoff)
                return math.exp(log_value)
            value,error = quad(maximum_density,lower,upper,epsabs=2e-12,epsrel=2e-11,limit=200)
            max_inner_error=max(max_inner_error,error)
            return value
        left,le = quad(outer,-math.inf,0.,epsabs=2e-12,epsrel=2e-11,limit=200)
        right,re = quad(outer,0.,b,epsabs=2e-12,epsrel=2e-11,limit=200)
        per_count.append(left+right)
        outer_errors.append(le+re)
    return math.fsum(per_count),per_count,math.fsum(outer_errors),max_inner_error


def joint_checks(risk,report,guard,output):
    cases=[(mu,r,q,eta,False) for mu,r,q,eta in
           itertools.product((-.6,0.,.9),(-.25,.35),(-.4,0.,.4),(.7,3.))]
    cases += [(mu,q*.9,q,eta,True) for mu,q,eta in
              itertools.product((-.6,0.,.9),(-.4,.4),(.7,3.))]
    v,sigma,b,t=.15,.7,.9,.8
    for mu,r,q,eta,conservation in cases:
        guard()
        result=risk.joint_ce(v,mu,sigma,b,t,r,q,eta,tolerance=1e-11)
        ledger=dict(outer_calls=0,inner_density_calls=0)
        with warnings.catch_warnings(record=True) as observed:
            warnings.simplefilter('always')
            moment,per_count,error,inner_error=quadrature_joint_moment(v,mu,sigma,b,t,r,q,eta,ledger,guard)
        if not math.isfinite(moment) or moment<=0:
            raise ArithmeticError('Invalid quadrature moment')
        reference=-math.log(moment)/eta
        vv,mm,ss,bb,tt,rr,qq,ee=map(mp.mpf,(v,mu,sigma,b,t,r,q,eta))
        shifted=mm-ee*qq*ss*ss
        scale=mp.exp(-ee*qq*(vv+mm*tt)+ee*ee*qq*qq*ss*ss*tt/2)
        tail=scale*mp_tail(32,vv,shifted,ss,bb,tt,-ee*(rr-qq*bb))
        difference=abs(result['estimate']-reference)
        allowance=5e-9*(1+abs(reference))+result['truncation_gap_bound']
        closed=q*(v+mu*t)-.5*eta*q*q*sigma*sigma*t
        passed=bool(difference<=allowance and tail<mp.mpf('1e-30'))
        if conservation:
            passed=passed and abs(reference-closed)<=allowance
        row=dict(v=v,mu=mu,sigma=sigma,b=b,t=t,r=r,q=q,eta=eta,
            conservation=conservation,result=result,reference_ce=reference,
            quadrature_moment=moment,quadrature_count_terms=per_count,
            outer_error_estimate_sum=error,maximum_inner_error_estimate=inner_error,
            weighted_count_tail_bound=str(tail),absolute_error=difference,
            acceptance_allowance=allowance,gaussian_conservation_value=closed if conservation else None,
            quadrature_warnings=[str(w.message) for w in observed],ledger=ledger,passed=passed)
        report['joint_cells'].append(row)
        if not passed:
            report['failures'].append(dict(section='joint',cell=len(report['joint_cells'])-1))
        write(output/'partial.json',report)


def kernel(starts, ends, duration, mu=.2, sigma=.7, barrier=.9, eta=1.5, reward=.1):
    """Vectorized positive joint kernel, split by endpoint sign before exponentiation."""
    v=np.asarray(starts,dtype=np.float64).reshape(-1,1)
    y=np.asarray(ends,dtype=np.float64).reshape(1,-1)
    variance=sigma*sigma*duration
    out=np.zeros((len(v),y.shape[1]))
    negative=y[0]<0
    for n in range(25):
        x=y+n*barrier
        log_normal=-.5*math.log(2*math.pi*variance)-(x-v-mu*duration)**2/(2*variance)
        upper=2*((n+1)*barrier-v)*(y-barrier)/variance
        if n==0:
            log_density=log_normal+np.log(-np.expm1(upper))
        else:
            log_density=np.empty_like(log_normal)
            log_density[:,~negative]=log_normal[:,~negative]+np.log(-np.expm1(upper[:,~negative]))
            lower=2*(n*barrier-v)*y[:,negative]/variance
            delta=2*barrier*(y[:,negative]-(n+1)*barrier+v)/variance
            log_density[:,negative]=log_normal[:,negative]+lower+np.log(-np.expm1(delta))
        out += np.exp(log_density-eta*reward*n)
    return out


def semigroup_checks(risk,report,guard,output):
    v,mu,sigma,b,eta,reward,s,t=.15,.2,.7,.9,1.5,.1,.35,.45
    arrays={}
    for order in (64,128,256):
        guard()
        roots,weights=np.polynomial.legendre.leggauss(order)
        points=np.concatenate([4*roots-4,b*(roots+1)/2])
        weights=np.concatenate([4*weights,b*weights/2])
        terminal=np.exp(-eta*.2*points*points)
        continuation=kernel(points,points,t)@(weights*terminal)
        direct=float((kernel([v],points,s+t)@(weights*terminal))[0])
        composed=float((kernel([v],points,s)@(weights*continuation))[0])
        direct_ce,composed_ce=-math.log(direct)/eta,-math.log(composed)/eta
        mean=risk.renewal_mean(v,mu,sigma,b,s,tail_tolerance=1e-12).terminal_mean_partial
        collapsed_moment=float((kernel([mean],points,t)@(weights*terminal))[0])
        mean_substitution=risk.count_ce(v,mu,sigma,b,s,reward,eta)['estimate']-math.log(collapsed_moment)/eta
        probability_mass=float((kernel([v],points,s+t,reward=0)@weights)[0])
        row=dict(points_per_interval=order,voltage_domain=[-8.,b],max_count=24,
            direct_ce=direct_ce,composed_ce=composed_ce,absolute_difference=abs(direct_ce-composed_ce),
            approximate_mean_substitution=mean_substitution,
            mean_substitution_minus_direct=mean_substitution-direct_ce,
            starting_voltage_after_mean_substitution=mean,
            unweighted_probability_mass=probability_mass)
        report['semigroup_grids'].append(row)
        arrays[f'points_{order}']=points
        arrays[f'weights_{order}']=weights
        arrays[f'continuation_moment_{order}']=continuation
        write(output/'partial.json',report)
    final,previous=report['semigroup_grids'][-2:][::-1]
    report['semigroup_convergence']=dict(
        direct_change=abs(final['direct_ce']-previous['direct_ce']),
        composed_change=abs(final['composed_ce']-previous['composed_ce']),
        final_composition_error=final['absolute_difference'])
    if any(value>2e-8 for value in report['semigroup_convergence'].values()):
        report['failures'].append(dict(section='semigroup',reason='Fixed convergence allowance exceeded'))
    np.savez_compressed(output/'semigroup_grids.npz',**arrays)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--implementation-sha256',required=True)
    parser.add_argument('--protocol-sha256',required=True)
    parser.add_argument('--runner-sha256',required=True)
    args=parser.parse_args()
    here=Path(__file__).resolve().parent
    bindings={'renewal_reference.py':REFERENCE_SHA,
              'renewal_risk.py':args.implementation_sha256,
              'RISK_PROTOCOL.md':args.protocol_sha256,
              Path(__file__).name:args.runner_sha256}
    for name,expected in bindings.items():
        if sha(here/name)!=expected:
            raise ValueError('Frozen input mismatch: '+name)
    args.output.mkdir(parents=True,exist_ok=False)
    started=time.perf_counter()
    cpu_started=time.process_time()
    report=dict(schema='signed-joint-renewal-risk-verification-v1',complete=False,
        source_bindings=bindings,count_cells=[],joint_cells=[],semigroup_grids=[],failures=[],
        environment=dict(python=platform.python_version(),numpy=np.__version__,
            scipy=scipy.__version__,mpmath=mp.__version__,platform=platform.platform()),
        scientific_timeout_seconds=300,training_steps=0,model_forward_calls=0,
        floating_point_enclosure=False)
    def guard():
        if time.perf_counter()-started>300:
            raise TimeoutError('Declared scientific wall limit exhausted')
    try:
        risk=importlib.import_module('renewal_risk')
        high_precision_counts(risk,report,guard,args.output)
        joint_checks(risk,report,guard,args.output)
        semigroup_checks(risk,report,guard,args.output)
        if len(report['count_cells'])!=576 or len(report['joint_cells'])!=48 or len(report['semigroup_grids'])!=3:
            raise AssertionError('Missing frozen cells')
        report['complete']=not report['failures']
    except Exception as exc:
        report['error']=type(exc).__name__+': '+str(exc)
        report['traceback']=traceback.format_exc()
    report['elapsed_seconds']=time.perf_counter()-started
    report['process_cpu_seconds']=time.process_time()-cpu_started
    report['max_rss_bytes']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
    write(args.output/'analysis.json',report)
    summary=dict(schema=report['schema'],complete=report['complete'],source_bindings=bindings,
        count_cells=len(report['count_cells']),joint_cells=len(report['joint_cells']),
        semigroup_grids=report['semigroup_grids'],semigroup_convergence=report.get('semigroup_convergence'),
        failures=report['failures'],error=report.get('error'),
        max_count_error=max((x['absolute_error'] for x in report['count_cells']),default=None),
        max_joint_error=max((x['absolute_error'] for x in report['joint_cells']),default=None),
        quadrature_warnings=sum(len(x['quadrature_warnings']) for x in report['joint_cells']),
        outer_calls=sum(x['ledger']['outer_calls'] for x in report['joint_cells']),
        inner_density_calls=sum(x['ledger']['inner_density_calls'] for x in report['joint_cells']),
        elapsed_seconds=report['elapsed_seconds'],process_cpu_seconds=report['process_cpu_seconds'],
        max_rss_bytes=report['max_rss_bytes'],training_steps=0,model_forward_calls=0,
        floating_point_enclosure=False)
    write(args.output/'summary.json',summary)
    files=[dict(path=p.name,bytes=p.stat().st_size,sha256=sha(p))
           for p in sorted(args.output.iterdir()) if p.is_file()]
    write(args.output/'artifact-manifest.json',dict(schema='hepta-artifact-manifest-v1',
        request_id='ndu-signed-joint-renewal-risk-20261214-v1',files=files))
    print(json.dumps(summary))
    return 0 if report['complete'] else 1


if __name__=='__main__':
    raise SystemExit(main())
