#!/usr/bin/env python3
"""Frozen high-precision and original-density joint VJP verification."""
import argparse
from functools import lru_cache
import hashlib
import itertools
import json
import math
import os
from pathlib import Path
import platform
import resource
import time
import traceback
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[key]='1'
import mpmath as mp
import numpy as np
import scipy
from numpy.polynomial.legendre import leggauss
import joint_renewal_vjp as production

EXPECTED = {
 'joint_renewal_vjp.py':'9d26ea7fb6e04554b79d361a65342b5e1353024b17bd949c0f167c562b85860e',
 'JOINT_LAW_VJP_ZH.md':'aa540bb5ec884d432dd70891aaecf014184706ae15e0bc4427c251b2c8243972',
 'JOINT_VJP_PROTOCOL.md':'f57f4f0d336cf89dca1033f439db5c83a3cb766787271d5b5241eeac57374bab',
 'frozen_count_law_vjp.py':'62d8cce690646036803d88ba2c6dfc1bbd0cf2c859f572a3cfd15fd84d780c6a',
 'renewal_risk.py':'88c9df7f2fe2252aebea6ea8075e85293c55ba991c2dfa52070aa03af6cbb015',
 'renewal_reference.py':'662be979fdec1eebaef3817ea63d7ba04452bc678d648f31e0adc9e179f2d7f1'}
LEDGER = dict(reference_tables=0,reference_hit_cdf_calls=0,reference_values=0,
 mp_derivative_comparisons=0,density_points=0,density_value_pairs=0,
 density_derivative_comparisons=0,production_derivative_terms=0,
 production_value_terms=0,production_count_calls=0,production_joint_calls=0)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def call_count(*case):
    result=production.count_reward_eta_vjp(*case)
    LEDGER['production_count_calls']+=1
    LEDGER['production_derivative_terms']+=result['terms']
    LEDGER['production_value_terms']+=result['value_result']['terms']
    return result


def call_joint(*case):
    result=production.joint_ce_vjp(*case)
    LEDGER['production_joint_calls']+=1
    LEDGER['production_derivative_terms']+=(result['count_physical']['derivative_terms']
                                           +result['count_payoff']['terms'])
    LEDGER['production_value_terms']+=result['count_physical']['value_result']['terms']
    return result


def save(path,value):
    path=Path(path)
    temp=path.with_suffix('.tmp')
    temp.write_text(json.dumps(value,indent=2,allow_nan=False)+'\n')
    temp.replace(path)


@lru_cache(maxsize=512)
def probabilities(v,mu,sigma,b,t):
    LEDGER['reference_tables']+=1
    scale=sigma*mp.sqrt(t)
    hits=[mp.mpf(1)]
    for n in range(1,130):
        d=n*b-v
        z,w=(mu*t-d)/scale,(-mu*t-d)/scale
        hits.append(mp.erfc(-z/mp.sqrt(2))/2
                    +mp.exp(2*mu*d/sigma**2)*mp.erfc(-w/mp.sqrt(2))/2)
        LEDGER['reference_hit_cdf_calls']+=1
    result=tuple(hits[n]-hits[n+1] for n in range(129))
    if min(result)<0:
        raise ArithmeticError('negative independent reference probability')
    return result


def reference_tail(v,mu,sigma,b,t,ell):
    n0,variance=mp.mpf(129),sigma*sigma*t
    d=n0*b-v-max(mu,mp.mpf(0))*t
    rho=mp.exp(ell-(b*d+b*b/2)/variance)
    if d<=0 or rho>=1:
        raise ArithmeticError('reference tail unavailable')
    lead=2*mp.exp(ell*n0-d*d/(2*variance))
    return lead/(1-rho),lead*(n0/(1-rho)+rho/(1-rho)**2)


def count_reference(v,mu,sigma,b,t,a,eta):
    LEDGER['reference_values']+=1
    p=probabilities(v,mu,sigma,b,t)
    if a==0:
        return mp.mpf(0),mp.mpf(0)
    if eta==0:
        value=a*mp.fsum(n*pn for n,pn in enumerate(p))
        return value,abs(a)*reference_tail(v,mu,sigma,b,t,mp.mpf(0))[1]
    s=-eta*a
    if abs(s)<mp.mpf('.1'):
        delta=mp.fsum(pn*mp.expm1(s*n) for n,pn in enumerate(p))
        tail=abs(s)*reference_tail(v,mu,sigma,b,t,max(s,mp.mpf(0)))[1]
        return -mp.log1p(delta)/eta,-mp.log1p(-tail/(1+delta))/abs(eta)
    partial=mp.fsum(pn*mp.exp(s*n) for n,pn in enumerate(p))
    tail=reference_tail(v,mu,sigma,b,t,s)[0]
    return -mp.log(partial)/eta,mp.log1p(tail/partial)/abs(eta)


def joint_reference(v,mu,sigma,b,t,r,q,eta):
    value,bound=count_reference(v,mu-eta*q*sigma*sigma,sigma,b,t,r-q*b,eta)
    return q*(v+mu*t)-eta*q*q*sigma*sigma*t/2+value,bound


def compare_mp(case,result,reference,indices,guard):
    point=tuple(map(mp.mpf,case))
    truth,tail=reference(*point)
    if 'value_result' in result:
        estimate=result['value_result']['estimate']
        gap=result['value_result']['truncation_gap_bound']
    else:
        estimate,gap=result['value'],result['value_truncation_gap']
    error=abs(mp.mpf(estimate)-truth)
    value_limit=gap+2e-12*(1+abs(float(truth)))
    row=dict(inputs=case,result=result,reference_value=str(truth),
             reference_value_tail=str(tail),value_error=float(error),
             value_allowance=value_limit,derivatives=[])
    passed=bool(error<=value_limit and tail<mp.mpf('1e-40'))
    for out_j,in_j in enumerate(indices):
        guard()
        checks=[]
        for exponent in (-18,-22):
            h=mp.mpf(10)**exponent*(1+abs(point[in_j]))
            plus,minus=list(point),list(point)
            plus[in_j]+=h
            minus[in_j]-=h
            up,up_error=reference(*plus)
            down,down_error=reference(*minus)
            derivative=(up-down)/(2*h)
            reference_error=(up_error+down_error)/(2*h)
            difference=abs(mp.mpf(result['gradient'][out_j])-derivative)
            limit=result['abs_truncation_bound'][out_j]+2e-11*(1+abs(float(derivative)))
            ok=bool(difference<=limit and reference_error<mp.mpf('1e-40'))
            checks.append(dict(h=str(h),reference=str(derivative),
                reference_tail=str(reference_error),absolute_error=float(difference),
                allowance=limit,passed=ok))
            LEDGER['mp_derivative_comparisons']+=1
        step_gap=abs(mp.mpf(checks[0]['reference'])-mp.mpf(checks[1]['reference']))
        step_limit=mp.mpf('1e-28')*(1+abs(mp.mpf(checks[1]['reference'])))
        ok=all(x['passed'] for x in checks) and step_gap<=step_limit
        passed=passed and bool(ok)
        row['derivatives'].append(dict(coordinate=in_j,checks=checks,
             step_gap=str(step_gap),step_allowance=str(step_limit),passed=bool(ok)))
    row['passed']=passed
    return row


def add_row(report,section,row):
    report[section].append(row)
    if not row['passed']:
        report['failures'].append(dict(section=section,index=len(report[section])-1))


def high_precision_sections(report,guard,out):
    for v,mu,sigma in itertools.product((-.2,.2),(-.6,.8),(.4,.9)):
        for r,eta in itertools.product((-.6,0.,.6),(0.,1e-12,.7,4.)):
            guard()
            case=(v,mu,sigma,.9,.8,r,eta)
            result=call_count(*case)
            row=compare_mp(case,result,count_reference,(5,6),guard)
            b0,b1=result['abs_truncation_bound']
            g0,g1=result['gradient']
            signs=(g0>=-b0-2e-11*(1+abs(g0))
                   and g1<=b1+2e-11*(1+abs(g1)))
            row['sign_checks']=bool(signs)
            if r==0:
                p=probabilities(*map(mp.mpf,case[:5]))
                mean=mp.fsum(n*x for n,x in enumerate(p))
                row['zero_reward_reference_mean']=str(mean)
                row['passed']=row['passed'] and mean>0 and abs(mp.mpf(g0)-mean)<=b0+2e-11*(1+abs(mean))
            row['passed']=bool(row['passed'] and signs)
            add_row(report,'count_cells',row)
        save(out/'partial.json',report)
    for mu,r,q,eta in itertools.product((-.6,.9),(-.25,.35),(-.4,0.,.4),(0.,1e-12,.7,3.)):
        guard()
        case=(.15,mu,.7,.9,.8,r,q,eta)
        result=call_joint(*case)
        row=compare_mp(case,result,joint_reference,tuple(range(8)),guard)
        add_row(report,'joint_cells',row)
        save(out/'partial.json',report)


@lru_cache(maxsize=2)
def quadrature(order):
    return leggauss(order)


def density_value(case,order):
    """Original-drift killed kernel difference; no production density/value."""
    v,mu,sigma,b,t,r,q,eta=case
    nodes,weights=quadrature(order)
    y=np.concatenate((4*nodes-4,b*(nodes+1)/2))[None,:]
    weights=np.concatenate((4*weights,b*weights/2))[None,:]
    n=np.arange(33,dtype='float64')[:,None]
    x=n*b+y
    variance=sigma*sigma*t
    normal=np.exp(-(x-v-mu*t)**2/(2*variance))/math.sqrt(2*math.pi*variance)
    upper=2*((n+1)*b-v)*(y-b)/variance
    lower=2*(n*b-v)*y/variance
    killed=np.where((n==0)|(y>=0),-np.expm1(upper),
                    np.exp(lower)*(-np.expm1(upper-lower)))
    density_weight=normal*killed*weights
    mass=float(density_weight.sum())
    reward=r*n+q*y
    if eta==0:
        value=float((density_weight*reward).sum())
    else:
        delta=float((density_weight*np.expm1(-eta*reward)).sum())
        value=-math.log1p(delta)/eta
    LEDGER['density_points']+=int(normal.size)
    return value,mass


def density_pair(case):
    low,lmass=density_value(case,128)
    high,hmass=density_value(case,256)
    difference=abs(high-low)
    allowance=1e-10*(1+abs(high))
    LEDGER['density_value_pairs']+=1
    return dict(value=high,lower_order_value=low,order_gap=difference,
                order_allowance=allowance,mass=hmass,lower_order_mass=lmass,
                passed=difference<=allowance)


def density_section(report,guard,out):
    for mu,r,q in itertools.product((-.6,.9),(-.25,.35),(-.4,.4)):
        guard()
        case=(.15,mu,.7,.9,.8,r,q,.7)
        result=call_joint(*case)
        base=density_pair(case)
        checks=[]
        passed=base['passed']
        for j in range(8):
            guard()
            comparisons=[]
            for scale in (1e-4,5e-5):
                h=scale*(1+abs(case[j]))
                plus,minus=list(case),list(case)
                plus[j]+=h
                minus[j]-=h
                up,down=density_pair(plus),density_pair(minus)
                derivative=(up['value']-down['value'])/(2*h)
                error=abs(result['gradient'][j]-derivative)
                allowance=result['abs_truncation_bound'][j]+1e-6*(1+abs(derivative))
                ok=up['passed'] and down['passed'] and error<=allowance
                comparisons.append(dict(h=h,reference=derivative,absolute_error=error,
                    allowance=allowance,plus=up,minus=down,passed=ok))
                LEDGER['density_derivative_comparisons']+=1
            step_gap=abs(comparisons[0]['reference']-comparisons[1]['reference'])
            step_allowance=2e-7*(1+abs(comparisons[1]['reference']))
            ok=all(c['passed'] for c in comparisons) and step_gap<=step_allowance
            passed=passed and ok
            checks.append(dict(coordinate=j,checks=comparisons,step_gap=step_gap,
                                step_allowance=step_allowance,passed=ok))
        row=dict(inputs=case,result=result,base_quadrature=base,derivatives=checks,
                 passed=bool(passed),certified_quadrature_error=False)
        add_row(report,'density_cells',row)
        save(out/'partial.json',report)


def residual_check(name,actual,expected,bound,scale):
    difference=abs(actual-expected)
    allowance=bound+2e-11*(1+scale)
    return dict(name=name,actual=actual,expected=expected,
                residual=difference,allowance=allowance,passed=difference<=allowance)


def structure_sections(report,guard,out):
    for mu,q,eta in itertools.product((-.6,.9),(-.5,.5),(0.,1e-12,.7,3.)):
        guard()
        v,s,b,t=.15,.7,1.,.8
        result=call_joint(v,mu,s,b,t,q*b,q,eta)
        g,e=result['gradient'],result['abs_truncation_bound']
        gaussian=q*(v+mu*t)-.5*eta*q*q*s*s*t
        checks=[residual_check('value',result['value'],gaussian,
                               result['value_truncation_gap'],abs(gaussian))]
        targets={0:q,1:q*t,2:-eta*q*q*s*t,4:q*mu-.5*eta*q*q*s*s,
                 7:-.5*q*q*s*s*t}
        checks.extend(residual_check(str(j),g[j],target,e[j],abs(g[j])+abs(target))
                      for j,target in targets.items())
        checks.append(residual_check('barrier_tangent',g[3]+q*g[5],0.,
                       e[3]+abs(q)*e[5],abs(g[3])+abs(q*g[5])))
        target=v+mu*t-eta*q*s*s*t
        checks.append(residual_check('terminal_tangent',g[6]+b*g[5],target,
                       e[6]+b*e[5],abs(g[6])+abs(b*g[5])+abs(target)))
        add_row(report,'conservation_cells',dict(inputs=(v,mu,s,b,t,q*b,q,eta),
            result=result,checks=checks,passed=all(c['passed'] for c in checks)))
    for mu,eta in itertools.product((-.6,.9),(0.,1e-12,.7,3.)):
        guard()
        case=(.15,mu,.7,.9,.8,0.,0.,eta)
        result=call_joint(*case)
        p=probabilities(*map(mp.mpf,case[:5]))
        mean=mp.fsum(n*pn for n,pn in enumerate(p))
        ev=mp.mpf(case[0])+mp.mpf(mu)*mp.mpf(case[4])-mp.mpf(case[3])*mean
        targets=[0.,0.,0.,0.,0.,float(mean),float(ev),0.]
        checks=[residual_check(str(j),result['gradient'][j],targets[j],
                  result['abs_truncation_bound'][j],abs(targets[j])+abs(result['gradient'][j]))
                for j in range(8)]
        add_row(report,'zero_payoff_cells',dict(inputs=case,result=result,
          mean_count_reference=str(mean),mean_voltage_reference=str(ev),checks=checks,
          passed=all(c['passed'] for c in checks)))
    save(out/'partial.json',report)


def main(args):
    started,cpu_started=time.perf_counter(),time.process_time()
    out=Path(args.output).resolve()
    if not 0<args.max_seconds<=300:
        raise ValueError('scientific bound must be in (0,300]')
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise ValueError('output must be absent or empty')
    out.mkdir(parents=True,exist_ok=True)
    report=dict(schema='joint_frozen_reset_vjp_v1',complete=False,
        count_cells=[],joint_cells=[],density_cells=[],conservation_cells=[],
        zero_payoff_cells=[],failures=[],failure=None)
    def guard():
        if time.perf_counter()-started>args.max_seconds:
            raise TimeoutError('cooperative scientific limit reached')
    try:
        directory=Path(__file__).resolve().parent
        report['source_bindings']={}
        for name,expected in EXPECTED.items():
            path=directory/name
            actual=sha(path)
            if actual!=expected:
                raise ValueError('source binding mismatch: '+name)
            report['source_bindings'][name]=dict(sha256=actual,bytes=path.stat().st_size)
        report['source_bindings'][Path(__file__).name]=dict(sha256=sha(__file__),bytes=Path(__file__).stat().st_size)
        report['runtime']=dict(python=platform.python_version(),numpy=np.__version__,
            scipy=scipy.__version__,mpmath=mp.__version__,threads=1,
            os=platform.system(),machine=platform.machine())
        mp.mp.dps=90
        high_precision_sections(report,guard,out)
        density_section(report,guard,out)
        structure_sections(report,guard,out)
        guard()
        expected_counts={'count_cells':96,'joint_cells':48,'density_cells':8,
                         'conservation_cells':16,'zero_payoff_cells':8}
        report['count_gate']=all(len(report[k])==n for k,n in expected_counts.items())
        report['count_gate']=report['count_gate'] and LEDGER['mp_derivative_comparisons']==1152 and LEDGER['density_derivative_comparisons']==128
        report['complete']=bool(report['count_gate'])
    except Exception:
        report['failure']=traceback.format_exc()
    report['cost']=dict(LEDGER,wall_seconds=time.perf_counter()-started,
        cpu_seconds=time.process_time()-cpu_started,
        peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
        neural_linear_MAC=0,training_steps=0,gpu_seconds=0,
        scope='special functions, sums, high-precision finite differences and quadrature')
    report['passed']=report['complete'] and not report['failures'] and report['failure'] is None
    mp_checks=[c for key in ('count_cells','joint_cells') for row in report[key]
               for d in row['derivatives'] for c in d['checks']]
    density_checks=[c for row in report['density_cells']
                    for d in row['derivatives'] for c in d['checks']]
    summary=dict(schema=report['schema'],complete=report['complete'],passed=report['passed'],
        counts={k:len(report[k]) for k in ('count_cells','joint_cells','density_cells',
                                         'conservation_cells','zero_payoff_cells')},
        cost=report['cost'],failed_cells=report['failures'],failure=report['failure'],
        max_mp_derivative_error=max((c['absolute_error'] for c in mp_checks),default=None),
        max_density_derivative_error=max((c['absolute_error'] for c in density_checks),default=None),
        max_mp_value_error=max((r['value_error'] for k in ('count_cells','joint_cells') for r in report[k]),default=None),
        count_eta_methods=sorted(set(r['result']['method'] for r in report['count_cells'])),
        count_voltage_independence_assumed=False,sampled_count_pathwise_AD=False,
        floating_point_enclosure=False,certified_quadrature_error=False,
        model_modified=False,trained=False)
    save(out/'analysis.json',report)
    save(out/'summary.json',summary)
    save(out/'partial.json',dict(complete=report['complete'],passed=report['passed'],
                                counts=summary['counts'],failure=report['failure']))
    names=('analysis.json','summary.json','partial.json')
    manifest=dict(schema='joint-reset-vjp-artifacts-v1',files=[
        dict(path=name,bytes=(out/name).stat().st_size,sha256=sha(out/name)) for name in names])
    save(out/'artifact-manifest.json',manifest)
    print(json.dumps(summary,allow_nan=False))
    return 0 if report['passed'] else 2


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',required=True)
    parser.add_argument('--max-seconds',type=float,default=300)
    raise SystemExit(main(parser.parse_args()))
