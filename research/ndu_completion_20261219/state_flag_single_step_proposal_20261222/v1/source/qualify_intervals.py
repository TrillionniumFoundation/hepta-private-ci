"""31 fixed boundary cases, 71 checks; independent exact Fraction series oracle."""
from fractions import Fraction as F
import hashlib
import json
import math
import os
import time
import traceback
from interval_math import Interval as I, SCALE, exp, log, COUNTS, exact_record
from proposal_math import odds, toward_zero

PLAN = {"cases": 31, "checks": 71, "exp_reference_degree": 256,
        "log_reference_terms": 192, "models": 0, "random_draws": 0}
EXP_INPUTS = (-32, -1, 0, 1, 32)
LOG_INPUTS = (F(1), F(2), F(1,2), F(3,8), F(2**17), F(1,2**160))
ODDS_INPUTS = ((F(0),-32),(F(1),32),(F(1,3),-32),(F(2,3),32))
ROUND_INPUTS = (F(0),F(32),F(1)+F(1,2**54),F(1)+F(3,2**54),
                F(1,2**1075),F(3,2**1075))
ROUND_EXPECTED = (0.0,32.0,1.0,1.0,0.0,float.fromhex('0x0.0000000000001p-1022'))


def exp_reference(x):
    """Positive direct Taylor at |x|, no binary range reduction or interval kernel."""
    x = F(x); a = abs(x); term = value = F(1)
    for k in range(1,257):
        term *= a/k
        value += term
    next_term = term*a/257
    tail = next_term/(1-a/258)
    low, high = value, value+tail
    return (1/high,1/low) if x < 0 else (low,high)


def log_reference(x):
    """Exact Fraction sums; loop reduction and a point-specific tail."""
    v, power = F(x), 0
    while v < 1: v *= 2; power -= 1
    while v >= 2: v /= 2; power += 1
    def series(z):
        result = sum((z**(2*k+1)/F(2*k+1) for k in range(192)),F(0))*2
        tail = 2*z**385/(385*(1-z*z))
        return result,result+tail
    a,b = series((v-1)/(v+1)); c,d = series(F(1,3))
    return (a+power*c,b+power*d) if power >= 0 else (a+power*d,b+power*c)


def contains(actual, lower, upper):
    return actual.lower() <= lower <= upper <= actual.upper()


def saved(value):
    if isinstance(value,I): return value.record()
    if isinstance(value,F): return exact_record(value)
    if isinstance(value,float): return {"hex":value.hex()}
    if isinstance(value,(tuple,list)): return [saved(x) for x in value]
    if isinstance(value,dict): return {k:saved(v) for k,v in value.items()}
    return value


def run(output):
    output.mkdir(exist_ok=False)
    wall,cpu = time.perf_counter_ns(),time.process_time_ns()
    before=dict(COUNTS); records=[]; checks=0; failure=None
    stream=(output/'CASES.jsonl').open('x',encoding='utf-8')
    def record(name, tests, evidence):
        nonlocal checks
        row={"case":name,"checks":tests,"evidence":saved(evidence)}
        records.append(row);checks+=len(tests)
        stream.write(json.dumps(row,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n')
        stream.flush();os.fsync(stream.fileno())
        if not all(tests.values()): raise AssertionError(name)
    try:
        value=I.ratio(-7,3); target=F(-7,3)
        record('ratio_negative',dict(encloses=contains(value,target,target),
            one_ulp=value.upper()-value.lower()<=F(1,SCALE)),dict(actual=value,target=target))
        value=I(-2*SCALE,3*SCALE)*I(-5*SCALE,7*SCALE)
        record('signed_interval_product',dict(lower=value.lower()==-15,upper=value.upper()==21),dict(actual=value))
        value=I(-2*SCALE,3*SCALE)/I(2*SCALE,4*SCALE)
        record('positive_interval_divisor',dict(lower=value.lower()==-1,upper=value.upper()==F(3,2)),dict(actual=value))
        source=I(SCALE//4,3*SCALE//4);value=source.times(-7)
        record('negative_integer_scale',dict(lower=value.lower()==F(-21,4),upper=value.upper()==F(-7,4)),dict(actual=value))
        for x in EXP_INPUTS:
            value=exp(I.ratio(x));lower,upper=exp_reference(x)
            record('exp_'+str(x),dict(reference_order=0<lower<=upper,
                contains_reference=contains(value,lower,upper),positive=value.lo>0),
                dict(input=x,actual=value,reference=(lower,upper)))
        for index,x in enumerate(LOG_INPUTS):
            value=log(I.fraction(x));lower,upper=log_reference(x)
            record('log_'+str(index),dict(reference_order=lower<=upper,
                contains_reference=contains(value,lower,upper)),dict(input=x,actual=value,reference=(lower,upper)))
        for index,(r,x) in enumerate(ODDS_INPUTS):
            value=odds(r,exp(I.ratio(x)));a,b=exp_reference(x)
            lower=r*a/(1-r+r*a);upper=r*b/(1-r+r*b)
            endpoint=(value.lo==value.hi==int(r)*SCALE) if r in (0,1) else (
                value.upper()<=r if x<0 else value.lower()>=r)
            record('odds_'+str(index),dict(range=0<=value.lo<=value.hi<=SCALE,
                contains_reference=contains(value,lower,upper),endpoint_or_direction=endpoint),
                dict(r=r,c=x,actual=value,reference=(lower,upper)))
        for index,(x,expected) in enumerate(zip(ROUND_INPUTS,ROUND_EXPECTED)):
            value=toward_zero(x);nxt=math.nextafter(value,math.inf)
            record('round_'+str(index),dict(bound=0<=F.from_float(value)<=x,
                exact_expected=value.hex()==expected.hex(),maximal=F.from_float(nxt)>x),
                dict(input=x,actual=value,expected=expected,next=nxt))
        invalid=(('divide_zero',lambda:I.ratio(1)/I(0,0),'strict_positive_divisor_required'),
            ('divide_cross_zero',lambda:I.ratio(1)/I(-1,1),'strict_positive_divisor_required'),
            ('log_zero',lambda:log(I(0,0)),'log_positive_lower_unresolved'),
            ('log_negative',lambda:log(I.ratio(-1)),'log_positive_lower_unresolved'),
            ('exp_range',lambda:exp(I(32*SCALE,32*SCALE+1)),'exp_fixed_argument_domain'),
            ('round_range',lambda:toward_zero(F(33)),'step_rounding_domain'))
        for name,call,message in invalid:
            caught=None
            try:call()
            except ValueError as error:caught=str(error)
            record(name,dict(rejected=caught==message),dict(expected=message,actual=caught))
        if (len(records),checks)!=(PLAN['cases'],PLAN['checks']):raise AssertionError('fixed_case_count')
    except BaseException as error:
        failure=dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc())
    finally:
        stream.close()
    result=dict(schema='hepta.scalar-c.interval-boundaries.v1',passed=failure is None,
        plan=PLAN,cases=len(records),checks=checks,failure=failure,
        algorithm_counts={k:COUNTS.get(k,0)-before.get(k,0) for k in set(COUNTS)|set(before)},
        wall_ns=time.perf_counter_ns()-wall,cpu_ns=time.process_time_ns()-cpu)
    raw=(output/'CASES.jsonl').read_bytes()
    result['records_identity']=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
    with (output/'RESULT.json').open('x',encoding='utf-8') as f:
        json.dump(result,f,sort_keys=True,separators=(',',':'),allow_nan=False)
        f.write('\n');f.flush();os.fsync(f.fileno())
    if failure:raise RuntimeError('interval_qualification_failed')
    return result
