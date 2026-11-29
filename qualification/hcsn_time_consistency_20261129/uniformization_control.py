"""Held-control tridiagonal finite-volume action and drift sensitivity.

Bounds concern exact-arithmetic Poisson truncation. Timing concerns entire
single-state operating-point kernels, including rate construction. No PyTorch
network fits or model quality selection are performed by this script.
"""
import argparse
import ctypes
import hashlib
import json
import math
import platform
import subprocess
import tempfile
import time
from pathlib import Path

import numpy as np
from scipy.linalg import expm_frechet
from scipy.special import gammaln, gammainc
from scipy.sparse import bmat, diags
from scipy.sparse.linalg import expm_multiply
from scipy.stats import poisson
from threadpoolctl import threadpool_limits

from grid_clock import SIGMA, initial

F64 = np.ctypeslib.ndpointer(np.float64, flags='C_CONTIGUOUS')


def rates(k, mu):
    grid = np.linspace(.015, 1.30, k)
    dist = np.diff(grid)
    volume = np.diff(np.r_[0,(grid[:-1]+grid[1:])/2,grid[-1]+dist[-1]/2])
    west = np.r_[grid[0],dist]
    diffusivity = SIGMA**2/2
    def flux(x):
        small = abs(x) < .01
        s = np.where(small,x,0.)
        z = np.where(small,1.,x)
        den = np.expm1(z)
        f = np.where(small,1-s/2+s*s/12-s**4/720+s**6/30240,z/den)
        d = np.where(small,-.5+s/6-s**3/180+s**5/5040,(den-z*np.exp(z))/den**2)
        return f,d
    up,du = flux(-mu*dist/diffusivity)
    down,dd = flux(mu*west/diffusivity)
    up = np.r_[0,up*diffusivity/(volume[:-1]*dist),0.]
    down = np.r_[0,down*diffusivity/(volume*west)]
    du = np.r_[0,-du/volume[:-1],0.]
    dd = np.r_[0,dd/volume]
    initial_full = initial(grid)
    start = np.r_[0,initial_full[:-1]]
    return (down,-up-down,up,dd,-du-dd,du,start)


def dense(k, mu, time_step):
    a,b,c,da,db,dc,start = rates(k,mu)
    def matrix(w,diag,e):
        return np.diag(w[1:],-1)+np.diag(diag)+np.diag(e[:-1],1)
    p,d = expm_frechet(time_step*matrix(a,b,c),time_step*matrix(da,db,dc))
    return start @ p,start @ d


def sparse(k, mu, time_step):
    a,b,c,da,db,dc,start = rates(k,mu)
    def matrix(w,diag,e):
        return diags([w[1:],diag,e[:-1]],[-1,0,1],format='csr')
    g = matrix(a,b,c).T
    dg = matrix(da,db,dc).T
    op = bmat([[g,None],[dg,g]],format='csr')
    out = expm_multiply(time_step*op,np.r_[start,np.zeros_like(start)])
    return np.array_split(out,2)


def compile_action(directory):
    source = Path(__file__).with_name('tridiagonal_action.c')
    library = Path(directory)/'action.so'
    before = time.perf_counter()
    subprocess.run(['cc','-O3','-std=c99','-fPIC','-shared',str(source),'-o',str(library)],check=True)
    lib = ctypes.CDLL(str(library))
    fun = lib.capped_poisson_action
    fun.restype = None
    fun.argtypes = [ctypes.c_int,ctypes.c_int]+[F64]*11
    return fun,time.perf_counter()-before


def uniform(k, mu, time_step, action, epsilon=1e-13):
    down,stay,up,dd,ds,du,start = rates(k,mu)
    omega = -stay.min()*(1+1e-12)
    intensity = omega*time_step
    # Quantile with a small guard, then a direct scalar tail audit.
    degree = max(1,int(poisson.isf(epsilon,intensity)))
    while gammainc(degree+1,intensity) > epsilon:
        degree += 1
    idx = np.arange(degree+1)
    weights = np.exp(-intensity+idx*math.log(intensity)-gammaln(idx+1))
    # P(N >= K) = sum of the true mass at K and the omitted mass.
    weights[-1] = gammainc(degree,intensity)
    value = np.empty_like(start)
    gradient = np.empty_like(start)
    work = np.empty(4*len(start))
    action(len(start),degree,np.ascontiguousarray(weights),down/omega,1+stay/omega,up/omega,
           dd/omega,ds/omega,du/omega,start,value,gradient,work)
    trunc=gammainc(degree+1,intensity)
    derivative_norm = np.max(abs(dd)+abs(ds)+abs(du))
    sensitivity_bound = derivative_norm/omega*(intensity*gammainc(degree,intensity)+degree*trunc)
    return value,gradient,dict(terms=degree+1,poisson_mean=float(intensity),
                               l1_truncation_bound=float(2*trunc),
                               l1_sensitivity_truncation_bound=float(sensitivity_bound),
                               poisson_sum_error=float(abs(weights.sum()-1)))


def run():
    with tempfile.TemporaryDirectory() as temp:
        action,compile_time = compile_action(temp)
        rows = []
        for k in (12,48,96,192,384):
            for dt in (1/64,.25):
                mu = .1
                methods = {'dense':lambda:dense(k,mu,dt), 'sparse':lambda:sparse(k,mu,dt),
                           'capped':lambda:uniform(k,mu,dt,action)}
                raw, times = {}, {arm:[] for arm in methods}
                rng=np.random.default_rng(20261130 + k + round(dt*64))
                for rep in range(6):
                    for key in rng.permutation(list(methods)):
                        tic=time.perf_counter()
                        result=methods[key]()
                        elapsed=time.perf_counter()-tic
                        raw[key] = result
                        if rep:
                            times[key].append(elapsed)
                pv,pd=raw['dense']
                row=dict(atoms=k,drift=mu,time=dt,uniform=raw['capped'][2],
                         seconds=times,medians={key:float(np.median(v)) for key,v in times.items()},
                         dense_hit=float(pv[0]),dense_hit_gradient=float(pd[0]))
                for key in ('sparse','capped'):
                    y,dy=raw[key][:2]
                    row[key+'_l1_value_error']=float(np.sum(np.abs(y-pv)))
                    row[key+'_l1_gradient_error']=float(np.sum(np.abs(dy-pd)))
                    row[key+'_mass_error']=float(abs(y.sum()-1))
                    assert min(y)>=-1e-13 and row[key+'_l1_value_error']<1e-9
                    assert row[key+'_l1_gradient_error']<1e-8
                rows.append(row)
    files=('tridiagonal_action.c','uniformization_control.py','grid_clock.py')
    return dict(compiler=subprocess.check_output(['cc','--version'],text=True).splitlines()[0],
                compile_and_load_seconds=compile_time,arch=platform.machine(),
                sources={f:hashlib.sha256(Path(__file__).with_name(f).read_bytes()).hexdigest() for f in files},
                protocol='five timed post-warmup repetitions, one BLAS thread, seeded interleaved order; rates included per arm',
                rows=rows)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',required=True,type=Path)
    with threadpool_limits(limits=1):
        data=run()
    with parser.parse_args().output.open('x') as out:
        json.dump(data,out,indent=2,allow_nan=False)
        out.write('\n')
