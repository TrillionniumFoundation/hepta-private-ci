"""Exact post-hoc convex bounds; this analyzer never changes candidates.

For the frozen numeric affine system, any |u_i|<=1/n, 0<=v_k<=100/m,
|z_j|<=1e-6/d gives the lower bound
 -u.t-v.b-B*||Phi.T u+A.T v+z||_1.
Exact clipping makes the bound independently valid even if the solver's
suggested dual is inaccurate. This is not a policy or float-decoder proof.
"""
import argparse
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import time
import numpy as np


def rat(value):
    value = float(value)
    if not math.isfinite(value): raise ValueError('finite numeric system required')
    return F(value)


def clip(value,lower,upper):
    return min(max(rat(value),lower),upper)


def objective(a,b,phi,target,delta):
    n,m,d = len(phi),len(a),len(delta)
    teacher = sum(abs(sum(rat(x)*y for x,y in zip(row,delta))-rat(t)) for row,t in zip(phi,target))/n
    hinge = sum(max(F(0),sum(rat(x)*y for x,y in zip(row,delta))-rat(t)) for row,t in zip(a,b))/m
    penalty = sum(map(abs,delta))/F(1000000*d)
    return teacher+100*hinge+penalty,hinge


def lower_bounds(a,b,phi,target,marginals):
    m,d = a.shape; n = len(phi)
    if len(marginals)!=m+2*d+2*n: raise ValueError('LP constraint dual axis')
    v = [clip(-x,F(0),F(100,m)) for x in marginals[:m]]
    z = [clip(-marginals[m+j]+marginals[m+d+j],-F(1,1000000*d),F(1,1000000*d)) for j in range(d)]
    u = [clip(-marginals[m+2*d+i]+marginals[m+2*d+n+i],-F(1,n),F(1,n)) for i in range(n)]
    av = [sum(rat(a[k,j])*v[k] for k in range(m)) for j in range(d)]
    coefficients = [av[j]+z[j]+sum(rat(phi[i,j])*u[i] for i in range(n)) for j in range(d)]
    constant = -sum(u[i]*rat(target[i]) for i in range(n))-sum(v[k]*rat(b[k]) for k in range(m))
    bound = constant-F(1,16)*sum(map(abs,coefficients))
    hinge_bound = (-sum(v[k]*rat(b[k]) for k in range(m))-F(1,16)*sum(map(abs,av)))/100
    return max(F(0),bound),max(F(0),hinge_bound),{'raw_affine_fit_lower_bound':str(bound),
        'raw_affine_hinge_lower_bound':str(hinge_bound),'u':list(map(str,u)),'v':list(map(str,v)),'z':list(map(str,z))}


def analyze(evidence):
    cpu,wall = time.process_time(),time.perf_counter()
    fit = json.loads((evidence/'development/fit.json').read_bytes())
    frozen = json.loads((evidence/'CANDIDATES_FROZEN_BEFORE_CONFIRMATION.json').read_bytes())
    path = evidence/'development/fit_numeric_system.npz'
    with np.load(path,allow_pickle=False) as data:
        a,b,phi,target = [data[k].copy() for k in ('a','b','phi','target')]
    lower,hinge_lower,dual = lower_bounds(a,b,phi,target,fit['lp']['inequality_dual_marginals'])
    parent = np.fromfile(evidence/'candidates/parent.f64le',dtype='<f8')
    mutable = np.r_[np.arange(144,192),195]
    records = {}
    for name in ('parent','lp49','adam49'):
        raw_body = (evidence/f'candidates/{name}.f64le').read_bytes()
        assert {'bytes':len(raw_body),'sha256':hashlib.sha256(raw_body).hexdigest()}==frozen['bodies'][name]
        body = np.fromfile(evidence/f'candidates/{name}.f64le',dtype='<f8')
        assert body.shape==parent.shape==(196,)
        delta = [rat(x)-rat(y) for x,y in zip(body[mutable],parent[mutable])]
        assert all(abs(x)<=F(1,16) for x in delta)
        upper,hinge = objective(a,b,phi,target,delta)
        assert lower<=upper and hinge_lower<=hinge
        records[name] = {'exact_objective':str(upper),'exact_objective_float':float(upper),
            'global_numeric_convex_lower_bound':str(lower),'suboptimality_upper_bound':str(upper-lower),
            'suboptimality_upper_bound_float':float(upper-lower),'exact_mean_hinge':str(hinge),
            'body_sha256':hashlib.sha256((evidence/f'candidates/{name}.f64le').read_bytes()).hexdigest()}
    return {'scope':'exact rational bound for saved affine fit objective and actual parameter words only',
        'decoder_correctness_or_NDU_proof':False,'new_models_or_training':0,
        'matrix':{'bytes':path.stat().st_size,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
                  'states':len(phi),'inequalities':len(a),'parameters':a.shape[1]},
        'arms':records,'exact_mean_hinge_lower_bound':str(hinge_lower),
        'numeric_surrogate_box_infeasible_proved':hinge_lower>0,'clipped_duals':dual,
        'cost':{'cpu_seconds':time.process_time()-cpu,'wall_seconds':time.perf_counter()-wall}}


if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('evidence',type=Path); parser.add_argument('output',type=Path)
    args=parser.parse_args(); result=analyze(args.evidence)
    with args.output.open('x') as stream: json.dump(result,stream,sort_keys=True,indent=2); stream.write('\n')
    print(json.dumps({k:v for k,v in result.items() if k not in ('clipped_duals','arms')}))
