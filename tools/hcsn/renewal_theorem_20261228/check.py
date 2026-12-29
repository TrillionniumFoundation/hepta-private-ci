"""Independent matrix-exponential and full sequence difference tests, CPU only."""
from hashlib import sha256
import json
import math
from pathlib import Path
import platform

import mpmath
import numpy as np
import scipy
from scipy.linalg import expm, expm_frechet
from scipy.optimize import brentq
from scipy.special import expit

import counter
import flow
from tools.hcsn.renewal_evidence_20261228 import runtime


def check(ok, label):
    if not ok:
        raise ArithmeticError(label)


def matrix(d, clock):
    """Original ODE in homogeneous coordinates, channel formulas expanded."""
    x = .825-d
    y = max(x,0.)
    z = math.exp(-y)
    c = 1-32375/22266*z+469/2474*z**3+(2944/11133+640/3711*y)*z**4
    p = (1+3*y)*math.exp(-3*y)
    h = (.625+.5*y)*math.exp(-2*y) if x >= 0 else 1-.375*math.exp(2*x)
    dc = -32375/22266*z+1407/2474*z**3+(9856/11133+2560/3711*y)*z**4
    dp = 9*y*math.exp(-3*y)
    dh = (.75+y)*math.exp(-2*y) if x >= 0 else .75*math.exp(2*x)
    f = np.array([[-.75, .1875*h, 3*(3*c+9*p)/64], [0., -.5-h,.5], [0.,0.,0.]])
    fd = np.array([[0., .1875*dh, 3*(3*dc+9*dp)/64], [0.,-dh,0.], [0.,0.,0.]])
    s = expit(clock)
    dt = .05+.95*s
    return dt*f, dt*fd, .95*s*(1-s)*f, dt


def local():
    near = brentq(lambda d: (.625+.5*(.825-d))*math.exp(-2*(.825-d))-.25,-1, .8)
    ds = [-24.,-4.,-.4,0.,.4,near-1e-9,near,near+1e-9,.825-1e-9,.825,.825+1e-9,1.,4.,24.]
    clocks = [-32.,-4.,-1.,0.,1.,4.,32.]
    corners = [[0.,0.,1.],[0.,1.,1.],[1.,0.,1.],[1.,1.,1.],[.31,.63,1.]]
    errors, maxima, n = np.zeros(4), np.zeros(3), 0
    for d in ds:
        for t in clocks:
            M, Md, Mt, dt = matrix(d,t)
            exact, dM = expm_frechet(M,Md)
            cM = expm_frechet(M,Mt, compute_expm=False)
            original = runtime.coefficients(np.array(d),np.array(t))
            for u in corners:
                st, (db,da,g), dd, dc = flow.step(d,t,u[:2])
                b,a,c,dr,e = original
                raw = [b*u[0]+a*u[1]+c, dr*u[1]+e]
                errors = np.maximum(errors,[np.max(abs((m@u)[:2]-v)) for m,v in
                                            ((exact,st),(dM,dd),(cM,dc),(exact,raw))])
                maxima = np.maximum(maxima,[max(db+g,da)*math.exp(.5*dt),max(map(abs,dd)),max(map(abs,dc))])
                check(min(st) >= -2e-15 and max(st) <= 1+2e-15, 'domain')
                n += 1
    check(errors.max() < 2e-14 and np.all(maxima <= [1+2e-15,flow.KD,flow.KT]), 'partials')
    return dict(cases=n, max_errors_state_drive_clock_original64=errors.tolist(),
                max_ratio_to_state_bound=maxima[0], max_drive_clock=maxima[1:].tolist(),
                collision_drive=near)


def stack(params, v=None, oracle=False):
    """P19 analytic total JVP vs independent ODE value path."""
    L = len(params['initial'])
    def tangent(key):
        return v[key] if v is not None else np.zeros_like(params[key])
    def linear(name, x, dx):
        M = params[name]
        bias = name+'_bias'
        return x@M.T+params[bias], dx@M.T+x@tangent(name).T+tangent(bias)
    x, dx = linear('input',params['x'],tangent('x'))
    trace, deriv = [], []
    for l in range(L):
        p = str(l)
        if oracle:
            z, dz = x/np.sqrt(np.mean(x*x,axis=1,keepdims=True)+1.e-6), np.zeros_like(x)
        else:
            z, dz = flow.normalize(x,dx)
        (d,dd),(t,dc),(r,dr) = [linear(n+p,z,dz) for n in ('drive','time','gate')]
        prev = params['initial'][l]
        if oracle:
            h = np.vstack((prev,np.ones(d.shape[1])))
            rows = []
            for i in range(len(d)):
                for j in range(d.shape[1]):
                    h[:,j] = expm(matrix(d[i,j],t[i,j])[0])@h[:,j]
                rows.append(h[:2].copy())
            st = np.array(rows)
            ds = np.zeros_like(st)
        else:
            st, ds = flow.scan(d,t,prev,dd,dc,tangent('initial')[l])
        g = expit(r)
        b = 6*(st[:,0]-.375)
        y, dy = linear('out'+p,b*g,6*ds[:,0]*g+b*g*(1-g)*dr)
        x, dx = x+y/math.sqrt(L), dx+dy/math.sqrt(L)
        trace.append(st)
        deriv.append(ds)
    out, dout = linear('head',x,dx)
    def flat(*args):
        return np.concatenate([np.ravel(u) for u in args])
    return flat(trace,x,out), flat(deriv,dx,dout), np.asarray(trace), out


def global_checks():
    rng = np.random.default_rng(287003)
    L, D, T = 4, 4, 12
    params = {'initial':rng.uniform(.1,.9,(L,2,D)), 'x':rng.uniform(-1,1,(T,D))}
    gains = []
    def new(name):
        params[name] = rng.normal(size=(D,D))*.1
        params[name+'_bias'] = rng.normal(size=D)*.06
    new('input')
    new('head')
    for i in range(L):
        names = [site+str(i) for site in ('drive','time','gate','out')]
        for name in names:
            new(name)
        gains.append(flow.gain(*(np.linalg.norm(params[name],ord=2) for name in names), L**-.5))
    errors = {}
    ref, _, states, out = stack(params)
    baseline = stack(params, oracle=True)[0]
    check(max(abs(ref-baseline)) < 2e-13, 'full-state value')
    for target in ('initial','x','input','drive','time','gate','out','head','bias','joint'):
        def eligible(k):
            return target == 'joint' or (target == 'bias' and k.endswith('_bias')) or (
                not k.endswith('_bias') and k.rstrip('0123456789') == target)
        v = {k:rng.normal(size=x.shape)*.1 if eligible(k) else np.zeros_like(x) for k,x in params.items()}
        check(any(np.any(x) for x in v.values()), 'empty direction')
        _, jvp, _, _ = stack(params,v)
        def trial(a):
            return stack({k:x+a*v[k] for k,x in params.items()}, oracle=True)[0]
        eps = 2.e-5
        fd = (trial(eps)-trial(-eps))/(2*eps)
        errors[target] = float(np.max(abs(fd-jvp)))
    check(max(errors.values()) < 5e-8, 'stack derivative')
    x = params['x'].copy()
    x[6:] *= -1
    shifted = stack(dict(params,x=x))
    check(np.array_equal(shifted[3][:6],out[:6]) and np.array_equal(shifted[2][:,:6],states[:,:6]),
          'future leak')
    B,H = flow.triangle(gains)
    initial = params['initial']
    shifted = stack(dict(params,initial=1-initial))[2]
    def norm(e):
        return np.linalg.norm(abs(e).max(axis=1),axis=1)
    e0 = prev = norm(2*initial-1)
    ratios = []
    for t in range(T):
        current = norm(states[:,t]-shifted[:,t])
        direct = flow.Q*prev+B@current
        ratios.append(float(np.max(current/direct)))
        s = t+1
        coeff = flow.Q**s*sum(math.comb(s+k-1,k)*np.linalg.matrix_power(B,k) for k in range(L))
        power = np.linalg.matrix_power(flow.Q*H,s)
        check(np.allclose(coeff,power,atol=1e-14,rtol=1e-13), 'nilpotent expansion')
        check(np.all(current <= coeff@e0+1e-13) and np.all(current <= direct+1e-13), 'forgetting')
        prev = current
    return dict(shape=[L,T,D], seed=287003, full_difference_errors=errors,
                full_value_error=float(max(abs(ref-baseline))), unchanged_prefix=6,
                maximum_ratio_to_triangular_bound=max(ratios))


def high_precision():
    with mpmath.workdps(80):
        m = mpmath.mpf
        errs = []
        for j in range(-256,769):
            v = m(j)/1024
            a = m(1) if not j else -mpmath.expm1(-v)/v
            b = -m('.5') if not j else ((v+1)*mpmath.exp(-v)-1)/v**2
            p = sum((-v)**i/math.factorial(i+1) for i in range(20))
            dp = -sum(i*(-v)**(i-1)/math.factorial(i+1) for i in range(1,20))
            # Tiny positive remainders can fall below mp's precision near v=0.
            check(p > 0 and p <= a+m('1e-75'), 'polynomial order')
            errs.append((abs(a-p),abs(b-dp)))
        bounds = [mpmath.exp(.25)*m('.75')**i/(21*math.factorial(i)) for i in (20,19)]
        maxima = [max(x) for x in zip(*errs)]
        check(all(x < y for x,y in zip(maxima,bounds)), 'polynomial remainder')
        return dict(grid=len(errs), max_value_slope=list(map(float,maxima)),
                    bound_value_slope=list(map(float,bounds)))


def main():
    hcsn = Path(runtime.__file__).resolve().parents[1]
    deps = ['renewal_evidence_20261228/'+f+'.py' for f in ['runtime','program']]
    deps += ['direct_stem_20261227/upstream/'+f+'.py' for f in ['model','config']]
    deps += ['direct_stem_20261227/program.py','internal_edit_20261228/local.py',
             'internal_edit_20261228/infer.py','foundation_20261227/artifacts.py']
    row = dict(local=local(), stack=global_checks(), polynomial=high_precision(),
               hard_switch=counter.switch(), actual_f32=counter.rounded(),
               out_of_profile_f32=counter.domain_failure(),
               numerical_checks_passed=True, python=platform.python_version(),
               packages={m.__name__:m.__version__ for m in (np,scipy,mpmath)},
               dependencies={name:sha256((hcsn/name).read_bytes()).hexdigest() for name in deps},
               programs={f.name:sha256(f.read_bytes()).hexdigest() for f in Path(__file__).parent.glob('*.py')})
    print(json.dumps(row, allow_nan=False, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
