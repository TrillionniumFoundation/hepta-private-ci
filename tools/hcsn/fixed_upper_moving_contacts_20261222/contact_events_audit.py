"""Audit contact counts on an explicitly defined Hermite diagnostic path.

Reads retained substep nodes only. Does not call step or pullback.
Rational polynomial positivity refers to the diagnostic interpolant,
not an interval proof of the continuous ODE or of channel evaluation.
"""
import os
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[key]='1'
import argparse
from dataclasses import replace
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import sys
import time
from unittest.mock import patch
import mpmath as mp
import numpy as np
from scipy.optimize import brentq
HERE=Path(__file__).resolve().parent
BASE=HERE.parent
sys.path.insert(0,str(BASE/'fixed_upper_moving_phase_20261222'))
from moving import MovingPhase


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def rational(value):
    return Fraction.from_float(float(value))


def mpq(value):
    return mp.mpf(value.numerator)/value.denominator


def polynomial(coefficients,s):
    a0,a1,a2,a3=map(mpq,coefficients)
    return a0+s*(a1+s*(a2+s*a3))


def derivative_minimum(coefficients,h):
    _,a1,a2,a3=coefficients
    candidates=[a1,a1+2*a2+3*a3]
    if a3>0:
        vertex=-a2/(3*a3)
        if 0<vertex<1:
            candidates.append(a1+2*a2*vertex+3*a3*vertex*vertex)
    return min(candidates)/h


def run():
    started=time.perf_counter()
    report_path=HERE/'QUALIFICATION.json'
    input_report_digest=sha(report_path.read_bytes())
    original=json.loads(report_path.read_text())
    tensor_path=HERE/original['tensor_artifact']['filename']
    if sha(tensor_path.read_bytes())!=original['tensor_artifact']['sha256']:
        raise ValueError('original tensor identity changed')
    for name,digest in original['sources_sha256'].items():
        if sha((BASE/name).read_bytes())!=digest:
            raise ValueError('original qualified source changed: '+name)
    arrays={}
    with np.load(tensor_path,allow_pickle=False) as archive:
        if set(archive.files)!=set(original['tensor_artifact']['arrays']):
            raise ValueError('tensor name set changed')
        for name,descriptor in original['tensor_artifact']['arrays'].items():
            a=archive[name]
            if (list(a.shape)!=descriptor['shape'] or str(a.dtype)!=descriptor['dtype']
                or sha(a.tobytes())!=descriptor['sha256']):
                raise ValueError('array identity changed: '+name)
            arrays[name]=a
    operator=MovingPhase(dt=original['protocol']['macro_duration'])
    if json.dumps(operator.configuration(),sort_keys=True)!=json.dumps(original['configuration'],sort_keys=True):
        raise ValueError('operator configuration differs from original')
    rows=[]
    work=dict(node_rhs_evaluations=0,target_inverses=0,neural_step_calls=0,
              neural_pullback_calls=0,parameter_updates=0,real_data_rows=0)
    mp.mp.dps=90
    def forbidden(*args,**kwargs):
        raise AssertionError('artifact contact audit must not call step/pullback')
    with patch.object(MovingPhase,'step',forbidden),patch.object(MovingPhase,'pullback',forbidden):
        for fixture in original['fixtures']:
            name=fixture['name']
            before=arrays[name+'_initial'];control=arrays[name+'_control']
            target=operator.model.solve_cost(float(control[1])).boundary
            work['target_inverses']+=1
            if not target<before[2]:
                raise ValueError('declared audit fixtures require monotonically decreasing b')
            bm,tm,lm=map(mp.mpf,(float(before[2]),float(target),operator.relaxation))
            def boundary(t):
                return bm-mp.expm1(-lm*t)*(tm-bm)
            reference_events=fixture['references'][-1]['events']
            for level in fixture['levels']:
                count=level['substeps'];prefix=name+f'_{count}_'
                saved=arrays[prefix+'stage_states']
                saved_b=arrays[prefix+'stage_boundaries']
                final=arrays[prefix+'value']
                nodes=np.vstack((saved[:,0,:],final[:2]))
                bnodes=np.r_[saved_b[:,0],final[2]]
                slopes=[]
                for xy,b in zip(nodes,bnodes):
                    c,p,*_=operator.channels(float(xy[0]),float(b))
                    slopes.append(float(control[0]-operator.damping*xy[0]-
                        operator.restoring*c-operator.risk_weight*p-xy[1]))
                    work['node_rhs_evaluations']+=1
                h=rational(operator.dt)/count
                coefficients=[];minima=[]
                for index in range(count):
                    x0,x1=map(rational,nodes[index:index+2,0])
                    f0,f1=map(rational,slopes[index:index+2])
                    coeff=(x0,h*f0,3*(x1-x0)-h*(2*f0+f1),
                           2*(x0-x1)+h*(f0+f1))
                    coefficients.append(coeff)
                    minima.append(derivative_minimum(coeff,h))
                minimum=min(minima)
                positive=minimum>0
                event_counts={};events=[]
                final_x=rational(nodes[-1,0])
                start_x=rational(nodes[0,0])
                for contact in ('lower','upper'):
                    if contact=='upper':
                        left=start_x-rational(operator.model.upper)
                        right=final_x-rational(operator.model.upper)
                        end_sign_exact=1 if right>0 else -1 if right<0 else 0
                    else:
                        left=start_x-rational(before[2])
                        # Exact enclosure: target <= b(T) <= b0.
                        end_low=final_x-rational(before[2])
                        end_high=final_x-rational(target)
                        if end_low>0:
                            end_sign_exact=1
                        elif end_high<0:
                            end_sign_exact=-1
                        else:
                            raise ArithmeticError('endpoint contact sign not resolved by exact monotone-boundary enclosure')
                    start_sign=1 if left>0 else -1 if left<0 else 0
                    if not positive or start_sign==0 or end_sign_exact==0:
                        raise ArithmeticError('strict path monotonicity or endpoint sign unresolved')
                    expected_count=1 if start_sign<0<end_sign_exact else 0
                    if start_sign>0>end_sign_exact:
                        raise ArithmeticError('positive derivative contradicts endpoint ordering')
                    event_counts[contact]=expected_count
                    if not expected_count:
                        continue
                    def node_contact(index):
                        t=mpq(h*index)
                        wall=mp.mpf(operator.model.upper) if contact=='upper' else boundary(t)
                        return mp.mpf(float(nodes[index,0]))-wall
                    crossing=next(index for index in range(1,count+1) if node_contact(index)>=0)
                    interval=crossing-1
                    coeff=coefficients[interval]
                    def gap(s):
                        value=mp.mpf(float(s))
                        t=mpq(h)*(interval+value)
                        wall=mp.mpf(operator.model.upper) if contact=='upper' else boundary(t)
                        return polynomial(coeff,value)-wall
                    root=brentq(lambda s:float(gap(s)),0.,1.,xtol=5e-324,
                                rtol=4*np.finfo(float).eps,maxiter=200)
                    ss=mp.mpf(root);tt=mpq(h)*(interval+ss)
                    _,a1,a2,a3=map(mpq,coeff)
                    speed=(a1+2*a2*ss+3*a3*ss*ss)/mpq(h)
                    if contact=='lower':
                        speed-=lm*(tm-bm)*mp.exp(-lm*tt)
                    reference=next(event for event in reference_events if event['contact']==contact)
                    events.append(dict(contact=contact,substep_index=interval,
                        substep_fraction=float(ss),time=float(tt),speed=float(speed),
                        residual=float(gap(root)),reference_time_error=abs(float(tt)-reference['time']),
                        reference_speed_error=abs(float(speed)-reference['speed'])))
                rows.append(dict(fixture=name,substeps=count,counts=event_counts,events=events,
                    exact_interpolant_x_derivative_positive=positive,
                    minimum_x_derivative_rational=str(minimum),
                    minimum_x_derivative_float_lower=float(np.nextafter(float(minimum),-np.inf)),
                    desired_counts={'lower':int(name=='lower'),'upper':int(name=='upper')}))
    checks=dict(all_sixteen_levels=len(rows)==16,
        same_contact_counts=all(row['counts']==row['desired_counts'] for row in rows),
        exact_rational_x_monotonicity=all(row['exact_interpolant_x_derivative_positive'] for row in rows),
        positive_crossing_speeds=all(event['speed']>0 for row in rows for event in row['events']),
        no_step_or_pullback=work['neural_step_calls']==0 and work['neural_pullback_calls']==0)
    if sha(report_path.read_bytes())!=input_report_digest:
        raise ValueError('original report changed during audit')
    if sha(tensor_path.read_bytes())!=original['tensor_artifact']['sha256']:
        raise ValueError('original tensor changed during audit')
    sources={**original['sources_sha256'],
        'fixed_upper_moving_contacts_20261222/contact_events_audit.py':sha(Path(__file__).read_bytes())}
    return dict(schema='hepta.hcsn.fixed-H.moving-contact-events.audit.v1',
        status='passed' if all(checks.values()) else 'failed',checks=checks,rows=rows,work=work,
        input_report_sha256=input_report_digest,input_tensor_sha256=original['tensor_artifact']['sha256'],
        input_arrays_verified=len(arrays),sources_sha256=sources,high_precision_digits=90,
        wall_seconds=time.perf_counter()-started,
        interpolation=dict(name='C1 piecewise cubic Hermite diagnostic through retained RK4 substep nodes',
            endpoints='retained stage-zero nodes and retained final endpoint',
            endpoint_slopes='original vector field evaluated at each retained node',
            coefficient_arithmetic='exact Fraction from the retained binary64 node and slope values',
            derivative_minimum='exact rational quadratic minimum on each closed unit subinterval',
            boundary='exact exponential with the computed binary64 target treated as the prescribed target',
            effect_on_original_experiment='none; no state endpoint, loss, VJP or saved experiment is changed'),
        interpretation=[
            'RK4 endpoints alone do not specify a unique continuous path; this audit explicitly defines its interpolant',
            'positive exact rational x derivative plus decreasing b proves no missing contact for that interpolant',
            'endpoint signs are resolved by exact rational comparisons and the target<=b(T)<=b0 enclosure',
            'event locations and speeds use 90-digit evaluation but are not outward interval enclosures',
            'the interpolation certificate is not an interval certificate for the true ODE or scalar-field evaluation',
            'the independent continuous ODE reference and every declared diagnostic interpolant have matching contact counts'])


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    if args.output.exists():
        raise FileExistsError('fresh audit output required')
    report=run()
    args.output.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print(json.dumps(dict(status=report['status'],checks=report['checks'],
        rows=[dict(fixture=row['fixture'],substeps=row['substeps'],counts=row['counts'],
            minimum_x_derivative=row['minimum_x_derivative_float_lower'],events=row['events'])
            for row in report['rows']],work=report['work'],wall_seconds=report['wall_seconds'])))
    raise SystemExit(0 if report['status']=='passed' else 1)
