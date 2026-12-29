"""Reproducible finite-domain HIA stress test. No network or training."""
import argparse
import ctypes as ct
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import platform
import resource
import tempfile
from time import perf_counter_ns

import numpy as np
import scipy
from scipy.optimize import brentq
from scipy.special import expit
from bridge import Clock,check,Q,LO,MAX_STEPS
import reference as ref

SEED = 1228281
SIZES = [(1048576,1),(65537,7),(257,1024),(129,2048),(127,2560),(32,4096),(8,8192)]
TOLERANCE = 1.e-4


def inputs(rng, start, length, d):
    x = rng.uniform(LO,-LO,(length,d,6))
    n = start + np.arange(length)[:,None]
    j = np.arange(d)[None,:]
    block = (n//16384+j)%6
    sign = 1-2*(n%2)
    const = block == 0
    # Includes many forgetful near-minimum-duration fixed points.
    x[const] = [-4.,-24.,-2.,.125,.125,.125]
    x[block==1] = [4.,24.,2.,-.125,.125,-.125]
    x[block==2] = [.825,0.,0.,.125,-.125,.125]
    for k,v in enumerate(-LO):
        x[:,:,k] = np.where(block==3,v*sign,x[:,:,k])
    return x


def split_check(jet, x, initial, raw):
    if len(x) > 1:
        mid = len(x)//2
        left = jet.window(x[:mid],initial)
        right = jet.window(x[mid:],left[-1,:,:4]/Q)
        check(np.array_equal(left,raw[:mid]) and np.array_equal(right,raw[mid:]),'time split')
    else:
        mid = len(initial)//2
        for sl in (slice(None,mid),slice(mid,None)):
            check(np.array_equal(jet.window(x[:,sl],initial[sl]),raw[:,sl]),'lane split')


def run(jet, stream, length, width, seed):
    rng = np.random.default_rng(seed)
    base = rng.uniform([0,0,-.125,-.125],[1,1,.125,.125],(width,4))
    base[0] = [0.,1.,.125,-.125]
    if width > 1:
        base[1] = [1.,0.,-.125,.125]
    state = base.copy()
    start_gap = abs(np.rint(base*Q)/Q-base).max(axis=0)
    peak, residual, p19 = np.zeros(6),np.zeros(6),np.zeros(2)
    ins,outs = sha256(base.tobytes()),sha256()
    slices = 0
    lowest, highest = 1.,0.
    budget = MAX_STEPS//width
    for start in range(0,length,budget):
        count = min(length-start,budget)
        x = inputs(rng,start,count,width)
        ins.update(x.tobytes())
        raw = jet.window(x,state)
        value = stream.window(x[:,:,:3],state[:,:2])
        check(np.array_equal(raw[:,:,[0,1,4]],value), 'forward disagreement')
        split_check(jet,x,state,raw)
        slices += 1
        outs.update(raw.tobytes())
        p19 = np.maximum(p19,ref.integer_check(raw,state))
        current = raw[:,:,:6]/Q
        reference = ref.oracle(x,base)
        errors = abs(current-reference)
        peak = np.maximum(peak,errors.max(axis=(0,1)))
        residual = np.maximum(residual,ref.local_residual(x,np.rint(state*Q)/Q,current))
        lowest, highest = min(lowest,float(current[:,:,:2].min())),max(highest,float(current[:,:,:2].max()))
        state = current[-1,:,:4].copy()
        base = reference[-1,:,:4].copy()
    bound = ref.propagated_bound(start_gap,residual)
    tighter = ref.propagated_bound(start_gap,residual,scaled=True)
    check(peak.max() <= TOLERANCE and (peak <= tighter+1.e-11).all()
          and (tighter<=bound).all(), 'trajectory error')
    return dict(steps=length,width=width,seed=seed,windows=slices,pairs=length*width,
                input_sha256=ins.hexdigest(),jet_output_sha256=outs.hexdigest(),
                state_range=[lowest,highest],peak=peak.tolist(),final=errors[-1].max(axis=0).tolist(),
                maximum_local_residual=residual.tolist(),initial_error=start_gap.tolist(),
                conditional_bound=bound.tolist(),scaled_conditional_bound=tighter.tolist(),
                max_p19_value_slope_error=p19.tolist(),
                split_equal=True, forward_equal=True, integer_recurrence_equal=True)


def edge(jet,stream):
    roots=[]
    rows=[]
    for clock in [-24.,-4.,0.,4.,24.]:
        dt = .05+.95/(1+np.exp(-clock))
        for v in [-.0001,0.,.0001]:
            goal = .25+v/dt
            d = brentq(lambda t:(.625+.5*(.825-t))*np.exp(-2*(.825-t))-goal,-1,.8,xtol=1.e-15)
            roots.append([clock,v,d])
            for delta in [-1.e-5,-1.e-8,-1/Q,0.,1/Q,1.e-8,1.e-5]:
                rows.append([d+delta,clock,0.,.125,-.125,.125])
        for d in [-4.,-.4,0.,.4,.825-1/Q,.825,.825+1/Q,4.]:
            rows.append([d,clock,2.,-.125,.125,-.125])
    x = np.repeat(np.array(rows)[None],4,axis=1)
    u = np.tile([[0.,0.,.125,.125],[0.,1.,.125,-.125],[1.,0.,-.125,.125],[1.,1.,-.125,-.125]],(len(rows),1))
    raw = jet.window(x,u)
    values = stream.window(x[:,:,:3],u[:,:2])
    check(np.array_equal(raw[:,:,[0,1,4]],values),'edge value')
    error = np.max(abs(ref.oracle(x,u)-raw[:,:,:6]/Q),axis=(0,1))
    check(error.max() < TOLERANCE,'edge accuracy')
    p = ref.integer_check(raw,u)
    return dict(roots=roots, cases=len(u), peak=error.tolist(),p19_value_slope_error=p)


def finite(jet):
    rng = np.random.default_rng(SEED)
    x = rng.uniform(LO*.75,-LO*.75,(43,7,6))
    check(np.min(abs(x[:,:,0]-.825)) > 1e-6,'finite-difference guard')
    u = rng.uniform([.2,.2,-.1,-.1],[.8,.8,.1,.1],(7,4))
    actual = jet.window(x,u)[:,:,[2,3,5]]/Q
    eps = 1.e-5
    target = (ref.independent(x,u,eps)-ref.independent(x,u,-eps))/(2*eps)
    err = np.max(abs(actual-target),axis=(0,1))
    check(err.max()<1.e-5,'finite differences')
    return dict(shape=list(x.shape),step=eps,errors=err.tolist())


def negative(jet):
    x,u = np.zeros((1,1,6)),np.zeros((1,4))
    tests = [(x[:0],u),(x[:,:,:5],u),(x,u[:,:2]),(x.astype(int),u),
             (x,u.astype(int)),(np.zeros((8193,1,6)),u),(x,np.empty((2,4)))]
    for j in range(6):
        for val in [LO[j]-.01,-LO[j]+.01,np.inf,np.nan]:
            a = x.copy()
            a[0,0,j] = val
            tests.append((a,u))
    for j in range(4):
        for val in ([-.01,1.01,np.nan] if j < 2 else [-8.01,8.01,np.nan]):
            a = u.copy()
            a[0,j] = val
            tests.append((x,a))
    before = jet.calls
    for case in tests:
        try:
            jet.window(*case)
        except ValueError:
            continue
        raise ValueError('accepted invalid input')
    check(before == jet.calls,'invalid data reached compiled path')
    return len(tests)


def scalar_checks(stream):
    # P19 Horner errors in integer units. Order refers to the rational
    # recurrence in the HIA source, evaluated from n=20 down to n=2.
    value,slope = Fraction(0),Fraction(0)
    a,half = Fraction(3,4),Fraction(1,2)
    for n in range(20,1,-1):
        value,slope = 1+(a*value+half)/n,1+(value+a*slope+half)/n
    checks = {}
    for name,left,right,fn in [('expneg29',0.,24.,lambda x:np.exp(-x)),
                               ('sigmoid29',-24.,24.,expit),
                               ('phi19',-.25,.75,lambda x:ref.flow.blend(x)[0])]:
        path = getattr(stream.lib,name)
        path.argtypes = (ct.c_int64,)
        path.restype = ct.c_int64
        points = np.linspace(left,right,8193)
        actual = np.array([path(round(x*Q)) for x in points])/Q
        err = float(abs(actual-fn(points)).max())
        check(err < (float(value/Q)+1e-14 if name=='phi19' else 1e-6), name+' envelope')
        checks[name] = dict(interval=[left,right],points=len(points),peak=err)
    return dict(grids=checks,phi19_roundoff_value_slope=[float(value/Q),float(slope/Q)])


def fixed(jet):
    # A posteriori check corresponding to the F32 example in the theorem report.
    x = np.zeros((2048,2,6))
    x[:,:,1] = -4
    state = np.zeros((2,4))
    state[1,:2] = 1.
    raw = jet.window(x,state)
    end = raw[-1,:,:4]/Q
    again = jet.window(x[:1],end)
    check(np.array_equal(again[0,:,:2],raw[-1,:,:2]),'settling')
    return dict(steps=len(x), drive=0,clock=-4, stationary=end[:,:2].tolist(),
                gap=abs(end[0,:2]-end[1,:2]).tolist(),unchanged_next=True)


def verify(directory,frontend):
    jet,stream = [Clock(directory,frontend,flag) for flag in (True,False)]
    tests = dict(edge=edge(jet,stream), negative=negative(jet), finite=finite(jet),
                 stationary=fixed(jet),scalars=scalar_checks(stream))
    cases = [run(jet,stream,n,d,SEED+i) for i,(n,d) in enumerate(SIZES)]
    here = Path(__file__).resolve().parent
    source = {p.name:sha256(p.read_bytes()).hexdigest() for p in here.iterdir()
              if p.suffix in ('.py','.hepta') and p.name in
              ('q29_stream.hepta','q29_jet.hepta','bridge.py','qualify.py','reference.py')}
    return dict(schema='hcsn.q29.renewal.sequence.v1', python=platform.python_version(),
                scipy=scipy.__version__, numpy=np.__version__, sources=source,
                real_reference_sha256=sha256(Path(ref.flow.__file__).read_bytes()).hexdigest(),
                builds={k.name:k.build for k in [jet,stream]}, tests=tests, cases=cases,
                main_pairs=sum(r['pairs'] for r in cases), units=['b','a','tangent_b','tangent_a','mix','tangent_mix'],
                max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, passed=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('second_frontend',type=Path)
    args = parser.parse_args()
    t = perf_counter_ns()
    with tempfile.TemporaryDirectory() as directory:
        result = verify(directory,args.second_frontend)
    result['total_wall_ns'] = perf_counter_ns()-t
    print(json.dumps(result,allow_nan=False,indent=2,sort_keys=True))
