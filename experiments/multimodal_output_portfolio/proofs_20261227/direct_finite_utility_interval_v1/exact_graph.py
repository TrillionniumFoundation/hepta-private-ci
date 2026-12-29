"""Independent exact-rational enclosure of five already-saved utility graphs.

No candidate imports, new generator/encoder/native/codec calls, or target reads.
The explicit real reference freezes exact saved quality, F64 coefficient,
increment and fee words, raw action log words, and uniform context weights.
"""
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path
from decimal import Decimal, localcontext
import hashlib
import json
import math
import os
import resource
import struct
import sys
import time

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent
EXPECTED_EXP = '8d725c0822acaeef2538975597ac634d20d213b7d279e09ed1e1b2d4acb00730'
EXP_SOURCE = BASE / 'root_logmass_gain_bridge_v1/interval_math.py'
if hashlib.sha256(EXP_SOURCE.read_bytes()).hexdigest() != EXPECTED_EXP:
    raise ValueError('Frozen independent exponential interval helper')
sys.path.insert(0, str(EXP_SOURCE.parent))
from interval_math import exp_interval, down, up

CHECKS = 0
EXP_CALLS = 0
LOG_CALLS = 0
ROOT_SOLVES = 0

def check(ok, why):
    global CHECKS
    CHECKS += 1
    if not ok:
        raise ValueError(why)

def point(x):
    x = F(x)
    return x, x

def bounded(lo, hi):
    check(lo <= hi, 'Ordered exact interval')
    return down(lo), up(hi)

def plus(a,b):
    return bounded(a[0]+b[0],a[1]+b[1])

def minus(a,b):
    return bounded(a[0]-b[1],a[1]-b[0])

def times(a,b):
    v = [x*y for x in a for y in b]
    return bounded(min(v),max(v))

def divide(a,b):
    check(b[0]>0 or b[1]<0,'Interval denominator excludes zero')
    return times(a,bounded(1/b[1],1/b[0]))

@lru_cache(maxsize=4096)
def exp_point(x):
    global EXP_CALLS
    EXP_CALLS += 1
    return exp_interval(x)

def exponential(a):
    return exp_point(a[0])[0],exp_point(a[1])[1]

@lru_cache(maxsize=4096)
def unit_log(y):
    """Positive atanh series for 1 <= y <= 2; exact geometric tail."""
    check(F(1) <= y <= F(2), 'Log series range [1,2]')
    z = (y-1)/(y+1)
    power = z
    total = F()
    for k in range(96):
        total += power/(2*k+1)
        power *= z*z
    tail = 2*power/(193*(1-z*z))
    return bounded(2*total,2*total+tail)

@lru_cache(maxsize=4096)
def log_point(x):
    global LOG_CALLS
    LOG_CALLS += 1
    check(x>0,'Log positive domain')
    k = x.numerator.bit_length()-x.denominator.bit_length()
    p = F(2)**k
    y = x/p
    while y < 1:
        y *= 2
        k -= 1
    while y >= 2:
        y /= 2
        k += 1
    return plus(unit_log(y),times(point(k),unit_log(F(2))))

def logarithm(a):
    check(a[0]>0,'Whole interval positive for log')
    return log_point(a[0])[0],log_point(a[1])[1]

def tanh2_point(x):
    y = abs(x)
    e = exp_point(2*y)
    t = bounded((e[0]-1)/(e[0]+1),(e[1]-1)/(e[1]+1))
    check(t[0]>=0,'Nonnegative tanh(abs(x)) interval')
    return bounded(t[0]*t[0],t[1]*t[1])

def tanh_square(a):
    aa,bb = tanh2_point(a[0]),tanh2_point(a[1])
    lo = F() if a[0] <= 0 <= a[1] else min(aa[0],bb[0])
    return bounded(lo,max(aa[1],bb[1]))

def inverse_cubic(rhs,rho,kappa):
    global ROOT_SOLVES
    ROOT_SOLVES += 1
    check(rho>=F(1,20) and kappa>=0,'Globally increasing cubic')
    def func(x):
        return (1+rho)*x+kappa*x*x*x
    def solve(t):
        lo,hi = F(-1),F(1)
        check(func(lo)<=t<=func(hi),'Fixed exact cubic bracket')
        for _ in range(224):
            mid=(lo+hi)/2
            fm=func(mid)
            if fm==t:
                return mid,mid
            if fm<t:
                lo=mid
            else:
                hi=mid
        check(func(lo)<=t<=func(hi),'Retained exact bisection bracket')
        return lo,hi
    a,b=solve(rhs[0]),solve(rhs[1])
    return bounded(a[0],b[1])

def certainty(logwords,actions):
    check(len(logwords)==len(actions),'Action count and law')
    mass=point(0)
    for word,a in zip(logwords,actions):
        if word is None:
            continue
        mass=plus(mass,exponential(minus(point(word),times(point(4),a))))
    return times(point(F(-1,4)),logarithm(mass))

def context(values):
    check(len(values)==2,'Two fixed contexts')
    mass=point(0)
    for v in values:
        mass=plus(mass,times(point(F(1,2)),exponential(times(point(-4),v))))
    return times(point(F(-1,4)),logarithm(mass))

def fword(x):
    word=x['f64_hex']
    if word=='-inf':
        return None
    value=float.fromhex(word)
    check(math.isfinite(value) and value.hex()==word,'Canonical original finite F64 word')
    raw=x.get('raw_le_hex',x.get('ieee754_le_hex'))
    check(struct.pack('<d',value).hex()==raw,'Original F64 hex and LE bytes agree')
    return F.from_float(value)

def tup(x):
    if type(x) is dict and set(x)=={'tuple'}:
        return tuple(tup(v) for v in x['tuple'])
    return x

def obj(x):
    out={}
    for k,v in x['dict_items']:
        k=tup(k)
        check(k not in out,'Unique typed dictionary key')
        out[k]=v
    return out

def fraction(x):
    check(set(x)=={'denominator','numerator'},'Saved exact Fraction schema')
    return F(int(x['numerator']),int(x['denominator']))

def array(x,shape):
    check(x['dtype']=='<f8' and x['shape']==list(shape),'Exact original array shape')
    raw=bytes.fromhex(x['raw_hex'])
    check(len(raw)==8*math.prod(shape),'Exact original array word count')
    values=tuple(F.from_float(v) for (v,) in struct.iter_unpack('<d',raw))
    return values

def encode(x):
    if isinstance(x,F):
        return {'numerator':str(x.numerator),'denominator':str(x.denominator)}
    if isinstance(x,tuple) or isinstance(x,list):
        return [encode(v) for v in x]
    if isinstance(x,dict):
        return {str(k):encode(v) for k,v in x.items()}
    return x

def approximate(x):
    with localcontext() as c:
        c.prec=45
        return str(Decimal(x.numerator)/Decimal(x.denominator))

def artifact(path):
    b=Path(path).read_bytes()
    return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}

def main():
    resource.setrlimit(resource.RLIMIT_CPU,(180,185))
    resource.setrlimit(resource.RLIMIT_AS,(512<<20,512<<20))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    start=time.monotonic()
    contract=json.loads((ROOT/'INPUT_BINDING.json').read_bytes())
    check(contract['new_scientific_calls_authorized']==0,'Pure analysis scope')
    inputs={}
    for k,r in contract['inputs'].items():
        p=Path(r['path']);check(artifact(p)=={v:r[v] for v in ('bytes','sha256')},'Pinned original input '+k)
        if p.suffix=='.json':
            inputs[k]=json.loads(p.read_bytes())
    original=obj(inputs['objectives']['actual_objectives'])
    policies={}
    for r in inputs['policy_words']['rows']:
        key=r['tree_kind'],tuple(tuple(a) for a in r['path'])
        check(key not in policies,'Unique original node policy')
        policies[key]=tuple(tuple(fword(v) for v in row) for row in r['rows'])
    scalars={}
    for r in inputs['scalar_words']['rows']:
        key=tuple(tuple(a) for a in r['path']),r['action'],r['row']
        check(key not in scalars,'Unique common C0 location')
        w=r['common_original_words']
        q,p=fword(w['complement']),fword(w['probability_plus'])
        xm,xp=map(fword,w['increments']['tuple'])
        rho,kappa,A=map(fword,w['coefficients']['tuple'])
        check(q>0 and p>0 and xp>xm,'Positive two-point raw law and ordered increments')
        check(min(q,p)/(q+p)*(xp-xm)**2>2*A*F(27,20),'Original common-box child-monotonicity premise')
        scalars[key]=(q/(q+p),p/(q+p),xp-xm,rho,kappa,A)
    check(len(scalars)==20 and len(policies)==22,'Complete original projection scope')
    all_rows=[]
    reports={}
    for name in ('base_dynamic','shared_dynamic','base_static','shared_static','strong_static'):
        o=obj(original[name]);static=o['static']
        gross={p:tuple(map(fraction,tup(v))) for p,v in obj(o['gross_exact']).items()}
        old={p:array(v,(2,)) for p,v in obj(o['values']).items()}
        emit,fee=fword(o['emit_fee_f64']),fword(o['refine_fee_f64'])
        base_fee=array(o['base_setup_copy_fee'],(2,));extra_fee=array(o['extra_root_fee'],(2,))
        check(set(gross)==set(old) and len(gross)==(1 if static else 21),'All exact saved terminal qualities')
        values={}
        local_errors=[]
        for path in sorted(gross,key=lambda p:(-len(p),p)):
            check(all(0<=g<=1 for g in gross[path]),'Exact terminal quality range')
            rows=[]
            for i in (0,1):
                actions=[point(gross[path][i]-emit),point(0),point(0)]
                if not static and len(path)<2:
                    for action in (1,2):
                        ym=values[path+((action,-1),)][i]
                        yp=values[path+((action,1),)][i]
                        q,p,dx,rho,kappa,A=scalars[(path,action,i)]
                        mean=plus(times(point(q),ym),times(point(p),yp))
                        z=divide(minus(yp,ym),point(dx))
                        rhs=minus(mean,times(point(A),tanh_square(z)))
                        actions[action]=minus(inverse_cubic(rhs,rho,kappa),point(fee))
                logs=policies[('static_tree' if static else 'dynamic_tree',path)][i]
                value=certainty(logs,actions)
                check(F(-7,20)<=value[0]<=value[1]<=1,'Entire reference node interval inside common box')
                delta=max(abs(value[0]-old[path][i]),abs(value[1]-old[path][i]))
                local_errors.append(delta)
                all_rows.append({'mode':name,'path':path,'row':i,'real_value_interval':value,
                    'actual_value_word':old[path][i],'actual_word_error_upper':delta})
                rows.append(value)
            values[path]=rows
        contexts=[minus(values[()][i],point(base_fee[i]+extra_fee[i])) for i in (0,1)]
        real=context(contexts)
        actual=fword(o['recursive_ndu'])
        error=max(abs(real[0]-actual),abs(real[1]-actual))
        check(real[1]-real[0]<F(1,1<<170),'Fixed high-precision enclosure width')
        check(error<F(1,1<<40),'Predeclared scientific-word numerical consistency bound')
        reports[name]={'real_NDU_interval':real,'real_NDU_interval_decimal_approximation':list(map(approximate,real)),
            'actual_F64_NDU_as_exact_real':actual,'actual_F64_NDU_decimal_approximation':approximate(actual),
            'actual_word_error_upper':error,'actual_word_error_upper_decimal_approximation':approximate(error),
            'largest_node_word_error_upper':max(local_errors),'nodes':len(gross),
            'real_context_intervals':contexts,'uniform_context_weights':(F(1,2),F(1,2))}
    gain=minus(reports['shared_dynamic']['real_NDU_interval'],reports['base_dynamic']['real_NDU_interval'])
    stop=minus(reports['shared_static']['real_NDU_interval'],reports['shared_dynamic']['real_NDU_interval'])
    check(gain[0]>F(256,2205),'Previously proved generation gain lower bound')
    check(stop[0]>F(3,100),'Same-owner Stop advantage persists in exact reference')
    for k,r in contract['inputs'].items():
        check(artifact(r['path'])=={v:r[v] for v in ('bytes','sha256')},'Original input unchanged '+k)
    result={'schema':'ndu.fixed-utility-exact-interval.v1','passed':True,'checks':CHECKS,
        'source_identity':artifact(__file__),'input_binding_identity':artifact(ROOT/'INPUT_BINDING.json'),
        'reference':contract['real_reference'],'modes':reports,'shared_dynamic_minus_base_dynamic':gain,
        'shared_dynamic_minus_base_dynamic_decimal_approximation':list(map(approximate,gain)),
        'shared_static_minus_shared_dynamic':stop,
        'shared_static_minus_shared_dynamic_decimal_approximation':list(map(approximate,stop)),
        'counts':{'node_rows':len(all_rows),'C0_interval_roots':ROOT_SOLVES,'distinct_exp_points':EXP_CALLS,'distinct_log_points':LOG_CALLS},
        'new_model_native_encoder_codec_scoring_target_calls':0,'candidate_imports':0,
        'generalization_dynamic_advantage_full_network_IEEE_claimed':False,
        'process':{'wall_seconds':time.monotonic()-start,'cpu_seconds':time.process_time(),'maximum_RSS_KiB':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}}
    output=ROOT/'first_analysis_v1';output.mkdir(exist_ok=False)
    for name,value in [('RESULT.json',result),('NODE_INTERVALS.json',all_rows)]:
        raw=(json.dumps(encode(value),sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
        with (output/name).open('xb') as f:
            f.write(raw);f.flush();os.fsync(f.fileno())
        check((output/name).read_bytes()==raw,'Complete result readback')
    print(json.dumps({'passed':True,'checks':CHECKS,'node_rows':len(all_rows),
        'gain_decimal_approximation':list(map(approximate,gain)),'stop_advantage_decimal_approximation':list(map(approximate,stop)),
        'result':artifact(output/'RESULT.json'),'new_scientific_calls':0},sort_keys=True),flush=True)

if __name__=='__main__':
    main()
