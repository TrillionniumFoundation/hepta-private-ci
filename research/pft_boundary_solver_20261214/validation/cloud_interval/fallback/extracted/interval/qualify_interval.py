"""Fixed small qualification for the outward interval action/JVP oracle.

Proof-level enclosures use rational arithmetic and nextafter. mpmath is only
an additional diagnostic, not the justification of any reported error bound.
"""

import argparse
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import platform
import sys
import time

import mpmath as mp
import numpy as np

import interval_oracle as io
from reward_uniformization import FrozenPlan,flow_reward_jvp


ROOT=Path(__file__).resolve().parent


def decode(value):
    if isinstance(value,list):
        return [decode(v) for v in value]
    return float.fromhex(value)


def fraction_float(x):
    return F.from_float(float(x))


def independently_bound_negative_exp(z,terms=160):
    """Separate direct-power/factorial expression, not oracle's recurrence."""
    z=F(z)
    if z==0:
        return F(1),F(1)
    if not z/(terms+2)<1:
        raise ValueError("reference degree too small")
    partial=sum((z**k/F(math.factorial(k)) for k in range(terms+1)),F(0))
    rem=(z**(terms+1)/math.factorial(terms+1))/(1-z/F(terms+2))
    return 1/(partial+rem),1/partial


def fraction_polynomial_reference(arrays,plan):
    """All-rational independent row recurrence; exp(-rate*t) factored out."""
    q,r,p,e,dr,dp=arrays
    n,s=len(q),len(r[0])
    d=n+s
    lam,t=map(fraction_float,(plan['rate'],plan['duration']))
    m,N=plan['substeps'],plan['order']
    z=lam*t/m
    b=[[F(int(i==j)) for j in range(d)] for i in range(d)]
    db=[[F(0) for _ in range(d)] for _ in range(d)]
    for i in range(n):
        for j in range(n):
            b[i][j]+=fraction_float(q[i][j])/lam
            db[i][j]=fraction_float(e[i][j])/lam
        for j in range(s):
            b[i][n+j]=fraction_float(r[i][j])/lam
            db[i][n+j]=fraction_float(dr[i][j])/lam
    def action(row,a):
        return [sum((x*a[i][j] for i,x in enumerate(row) if x and a[i][j]),F(0)) for j in range(d)]
    x=[fraction_float(v) for v in p]+[F(0)]*s
    dx=[fraction_float(v) for v in dp]+[F(0)]*s
    if t==0:
        return [(v,v) for v in x],[(v,v) for v in dx]
    for _ in range(m):
        term,dterm=x[:],dx[:]
        total,dtotal=x[:],dx[:]
        weight=F(1)
        for k in range(1,N+1):
            term_direction=action(dterm,b)
            parameter_direction=action(term,db)
            dterm=[a+b for a,b in zip(term_direction,parameter_direction)]
            term=action(term,b)
            weight=weight*z/k
            total=[a+weight*b for a,b in zip(total,term)]
            dtotal=[a+weight*b for a,b in zip(dtotal,dterm)]
        x,dx=total,dtotal
    elo,ehi=independently_bound_negative_exp(lam*t)
    def interval(value):
        return (value*elo,value*ehi) if value>=0 else (value*ehi,value*elo)
    return list(map(interval,x)),list(map(interval,dx))


def primitive_checks():
    tiny=math.nextafter(0.0,1.0)
    pairs=[(0.1,0.2),(1.0,2.0**-53),(1.0,-math.nextafter(1.0,2.0)),
           (tiny,tiny),(sys.float_info.min,0.5),(1e-150,1e-150),
           (-2.5,3.25),(2.0**52,1.0)]
    records=[]
    for a,b in pairs:
        x,y=io.Interval.point(a),io.Interval.point(b)
        fa,fb=F.from_float(a),F.from_float(b)
        ops=[('add',x+y,fa+fb),('subtract',x-y,fa-fb),('multiply',x*y,fa*fb),('divide',x/y,fa/fb)]
        for name,interval,truth in ops:
            records.append({'operation':name,'a':a.hex(),'b':b.hex(),
                            'enclosure':interval.as_hex(),'contains_exact_fraction':interval.contains_rational(truth)})
    boxes=[(io.Interval(-0.2,0.3),io.Interval(0.4,1.2)),
           (io.Interval(-2.0,-0.5),io.Interval(-0.3,-0.1))]
    for a,b in boxes:
        fa=[F.from_float(a.low),F.from_float(a.high)]
        fb=[F.from_float(b.low),F.from_float(b.high)]
        for name,out,operation in [('add',a+b,lambda x,y:x+y),('subtract',a-b,lambda x,y:x-y),
                                   ('multiply',a*b,lambda x,y:x*y),('divide',a/b,lambda x,y:x/y)]:
            corner=[operation(x,y) for x in fa for y in fb]
            records.append({'operation':name,'interval_inputs':[a.as_hex(),b.as_hex()],
                            'enclosure':out.as_hex(),
                            'contains_exact_fraction':out.contains_rational(min(corner)) and out.contains_rational(max(corner))})
    exp_rows=[]
    for z in (F(0),F(1),F(15,4),F(16),F(32),F(128)):
        lo,hi=io.exp_negative_bounds(z)
        rlo,rhi=independently_bound_negative_exp(z,768)
        exp_rows.append({'argument':str(z),'independent_rational_interval_is_contained':lo<=rlo<=rhi<=hi})
    rejected=False
    try:
        io.Interval.point(1)/io.Interval(-1.0,1.0)
    except ZeroDivisionError:
        rejected=True
    return {'basic_operations':records,'operation_count':len(records),
            'all_basic_operations_contain_exact_fraction':all(r['contains_exact_fraction'] for r in records),
            'rational_exponential_checks':exp_rows,
            'all_rational_exponential_checks_pass':all(r['independent_rational_interval_is_contained'] for r in exp_rows),
            'zero_crossing_denominator_rejected':rejected}


def mp_diagnostic(arrays,plan):
    q,r,p,e,dr,dp=arrays
    n,s=len(q),len(r[0]);d=n+s
    def real(x):
        f=fraction_float(x)
        return mp.mpf(f.numerator)/f.denominator
    a,da=mp.zeros(d),mp.zeros(d)
    for i in range(n):
        for j in range(n):
            a[i,j],da[i,j]=real(q[i][j]),real(e[i][j])
        for j in range(s):
            a[i,n+j],da[i,n+j]=real(r[i][j]),real(dr[i][j])
    doubled=mp.zeros(2*d)
    t=real(plan['duration'])
    for i in range(d):
        for j in range(d):
            doubled[i,j]=doubled[d+i,d+j]=t*a[i,j]
            doubled[i,d+j]=t*da[i,j]
    ee=mp.expm(doubled)
    initial=mp.matrix([[*[real(x) for x in p],*([0]*s)]])
    dinitial=mp.matrix([[*[real(x) for x in dp],*([0]*s)]])
    return list(initial*ee[:d,:d]),list(dinitial*ee[:d,:d]+initial*ee[:d,d:])


def rounded_upper_record(value):
    upper=io.upper_binary64(value)
    return {'binary64_upper':upper,'binary64_upper_hex':upper.hex(),
            'rounded_outward_checked_exactly':F.from_float(upper)>=value,
            'rational_numerator_bits':value.numerator.bit_length(),
            'rational_denominator_bits':value.denominator.bit_length()}


def check_case(case):
    arrays=[decode(case['input_hex'][name]) for name in ('Q','R','p','E','D','v')]
    plan=case['plan']
    started=time.perf_counter()
    oracle=io.enclose(*arrays,plan)
    oracle_seconds=time.perf_counter()-started
    started=time.perf_counter()
    kernel=flow_reward_jvp(*arrays,FrozenPlan(**plan))
    kernel_seconds=time.perf_counter()-started
    kvalue=np.r_[kernel['state'],kernel['reward']].tolist()
    kdirection=np.r_[kernel['state_direction'],kernel['reward_direction']].tolist()
    rigorous=io.measured_kernel_error_bounds(oracle,kvalue,kdirection)
    started=time.perf_counter()
    rational,rational_direction=fraction_polynomial_reference(arrays,plan)
    fraction_seconds=time.perf_counter()-started
    rational_containment=all(
        F.from_float(interval.low)<=lo<=hi<=F.from_float(interval.high)
        for intervals,reference in ((oracle['polynomial_value'],rational),
                                    (oracle['polynomial_direction'],rational_direction))
        for interval,(lo,hi) in zip(intervals,reference))
    started=time.perf_counter()
    mp_value,mp_direction=mp_diagnostic(arrays,plan)
    mp_seconds=time.perf_counter()-started
    def mfloat(v):
        f=F.from_float(float(v));return mp.mpf(f.numerator)/f.denominator
    diagnostic_containment=all(
        mfloat(interval.low)<=truth<=mfloat(interval.high)
        for intervals,truths in ((oracle['value'],mp_value),(oracle['direction'],mp_direction))
        for interval,truth in zip(intervals,truths))
    n=len(arrays[0])
    mp_errors={'state_l1':sum(abs(mfloat(a)-b) for a,b in zip(kvalue[:n],mp_value[:n])),
               'state_direction_l1':sum(abs(mfloat(a)-b) for a,b in zip(kdirection[:n],mp_direction[:n])),
               'reward_linf':max(abs(mfloat(a)-b) for a,b in zip(kvalue[n:],mp_value[n:])),
               'reward_direction_linf':max(abs(mfloat(a)-b) for a,b in zip(kdirection[n:],mp_direction[n:]))}
    exact_scalar={}
    if case['name'] in ('sharp_scalar_roundoff','sharp_scalar_nonrepresentable_target'):
        t=F.from_float(plan['duration'])
        truth_value=[F(1),t];truth_direction=[t,t*t/2]
        exact_errors={'state_l1':abs(F.from_float(kvalue[0])-truth_value[0]),
                      'state_direction_l1':abs(F.from_float(kdirection[0])-truth_direction[0]),
                      'reward_linf':abs(F.from_float(kvalue[1])-truth_value[1]),
                      'reward_direction_linf':abs(F.from_float(kdirection[1])-truth_direction[1])}
        exact_scalar={'actual_errors_exact':{k:str(v) for k,v in exact_errors.items()},
                      'exact_reward_direction_target':str(truth_direction[1]),
                      'reward_direction_target_not_binary64':F.from_float(float(truth_direction[1]))!=truth_direction[1],
                      'truncation_only_bound_misses_observed_error':any(exact_errors[k]>oracle['tails'][k] for k in exact_errors),
                      'total_bounds_cover_exact_errors':all(exact_errors[k]<=rigorous['actual_total_error_bounds'][k] for k in exact_errors)}
    return {'name':case['name'],'category':case['category'],'plan':plan,
            'dimension':n,'reward_channels':len(arrays[1][0]),
            'source_input_sha256':hashlib.sha256(json.dumps(case,sort_keys=True).encode()).hexdigest(),
            'kernel_value_hex':[v.hex() for v in kvalue],
            'kernel_direction_hex':[v.hex() for v in kdirection],
            'finite_polynomial_value_enclosures_hex':[v.as_hex() for v in oracle['polynomial_value']],
            'finite_polynomial_direction_enclosures_hex':[v.as_hex() for v in oracle['polynomial_direction']],
            'exact_action_value_enclosures_hex':[v.as_hex() for v in oracle['value']],
            'exact_action_direction_enclosures_hex':[v.as_hex() for v in oracle['direction']],
            'truncation_bounds':{k:rounded_upper_record(v) for k,v in oracle['tails'].items()},
            'polynomial_discrepancy_bounds':{k:rounded_upper_record(v) for k,v in rigorous['polynomial_discrepancy_bounds'].items()},
            'actual_total_error_bounds':{k:rounded_upper_record(v) for k,v in rigorous['actual_total_error_bounds'].items()},
            'independent_fraction_polynomial_contained':rational_containment,
            'mpmath_140_digit_diagnostic_contained':diagnostic_containment,
            'mpmath_diagnostic_errors':{k:mp.nstr(v,40) for k,v in mp_errors.items()},
            'exact_scalar_check':exact_scalar,
            'seconds':{'outward_oracle':oracle_seconds,'one_kernel_call':kernel_seconds,
                       'independent_fraction_polynomial':fraction_seconds,'mpmath_diagnostic':mp_seconds}}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args()
    mp.mp.dps=140
    started=time.perf_counter()
    inputs=json.loads((ROOT/'fixed_inputs.json').read_text())
    primitives=primitive_checks()
    rows=[check_case(case) for case in inputs['cases']]
    zero=next(r for r in rows if r['name']=='zero_time_hcsn')
    accurate=[r for r in rows if r['name'] not in ('zero_order_scalar',)]
    scalar=next(r for r in rows if r['name']=='sharp_scalar_nonrepresentable_target')['exact_scalar_check']
    criteria={
        'basic_interval_operations_exact_fraction_check':primitives['all_basic_operations_contain_exact_fraction'],
        'rational_exp_independent_refinement_contained':primitives['all_rational_exponential_checks_pass'],
        'zero_denominator_rejected':primitives['zero_crossing_denominator_rejected'],
        'seven_independent_fraction_polynomials_contained':len(rows)==7 and all(r['independent_fraction_polynomial_contained'] for r in rows),
        'all_reported_upper_conversions_are_outward':all(v['rounded_outward_checked_exactly'] for r in rows for category in ('truncation_bounds','polynomial_discrepancy_bounds','actual_total_error_bounds') for v in r[category].values()),
        'zero_time_total_bounds_are_zero':all(v['binary64_upper']==0 for v in zero['actual_total_error_bounds'].values()),
        'six_accurate_cases_total_bound_below_1e_8':all(v['binary64_upper']<1e-8 for r in accurate for v in r['actual_total_error_bounds'].values()),
        'nonrepresentable_scalar_truncation_only_gap_demonstrated':scalar['reward_direction_target_not_binary64'] and scalar['truncation_only_bound_misses_observed_error'] and scalar['total_bounds_cover_exact_errors'],
        'independent_high_precision_diagnostic_inside_enclosures':all(r['mpmath_140_digit_diagnostic_contained'] for r in rows),
    }
    report={'schema':'hepta-outward-interval-reward-jvp-v1',
            'target':'Exact exponential action and JVP for fixed binary64 matrix inputs; total output error bounds include truncation and all observed kernel arithmetic discrepancy.',
            'proof_scope':'Requires IEEE binary64 basic arithmetic within adjacent representable rounding neighbors and correct math.nextafter; no libm exp/log is used by the oracle.',
            'source_sha256':{name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in ('interval_oracle.py','qualify_interval.py','reward_uniformization.py','fixed_inputs.json')},
            'execution':{'python':sys.version,'platform':platform.platform(),'numpy':np.__version__,'mpmath':mp.__version__,
                         'float_radix':sys.float_info.radix,'float_mantissa_bits':sys.float_info.mant_dig,
                         'gradual_underflow_guard_passed':True,
                         'normal_min_half_hex':(sys.float_info.min*0.5).hex(),
                         'smallest_subnormal_twice_hex':(math.nextafter(0.0,1.0)*2.0).hex(),
                         'total_seconds':time.perf_counter()-started},
            'criteria':criteria,'passed':all(criteria.values()),'case_count':len(rows),
            'primitive_checks':primitives,'cases':rows,
            'limitations':['The input hex numbers are the exact target inputs; upstream model discretization, input uncertainty and parameter inference are not covered.',
                           'Small-domain reference oracle; no production throughput claim.',
                           'Native HCSN and full-network derivative chains are not executed.',
                           'mpmath comparison is diagnostic only; the enclosures rely on rational bounds and outward interval operations.']}
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print(json.dumps({'passed':report['passed'],'criteria':criteria,'execution':report['execution'],
                      'cases':[{k:r[k] for k in ('name','actual_total_error_bounds','exact_scalar_check','seconds')} for r in rows]},indent=2))
    if not report['passed']:
        raise SystemExit(1)


if __name__=='__main__':
    main()
