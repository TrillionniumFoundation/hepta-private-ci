"""Same-input long-sequence BPTT, table construction, error and warm/cold clocks."""
import argparse
import ctypes as ct
import hashlib
import json
import math
from pathlib import Path
import platform
import subprocess
import tempfile
import time

import numpy as np
import scipy
from scipy.linalg import expm
from scipy.special import exprel
from threadpoolctl import threadpool_limits

HERE=Path(__file__).resolve().parent
SIGMA,DT=.23,.125
SOURCE_SHA='70a84c0e350cd4e04d3bf9bacb4dfc6879f12113'
F=np.ctypeslib.ndpointer(np.float64,flags='C_CONTIGUOUS')

def git_blob(data):
    return hashlib.sha1(('blob %d\0'%len(data)).encode()+data).hexdigest()

def compile_lib(directory,upstream):
    assert git_blob(upstream.read_bytes())==SOURCE_SHA
    shared=Path(directory)/'seq.so'
    cmd=['cc','-O3','-std=c99','-shared','-fPIC',str(HERE/'sequence.c'),str(upstream),'-lm','-o',str(shared)]
    t=time.perf_counter()
    subprocess.run(cmd,check=True)
    lib=ct.CDLL(str(shared))
    func=lib.sequence
    I,D=ct.c_int,ct.c_double
    func.argtypes=[I,I,I,F,D,D,I,F,I,D,D,F,F,F,F,F,F,F,F]
    func.restype=I
    return func,time.perf_counter()-t

def geometry(grid):
    gap=np.diff(grid)
    west=np.r_[grid[0],gap]
    east=np.r_[gap,gap[-1]]
    volume=.5*(west+east)
    volume[0]+=.5*west[0]
    return west,east,volume

def transition(grid,mu):
    w,e,v=geometry(grid)
    d=SIGMA**2/2
    lo=d/(w*v*exprel(mu*w/d))
    hi=d/(e*v*exprel(-mu*e/d))
    hi[-1]=0
    diag=np.r_[0.,-lo-hi]
    g=np.diag(diag)+np.diag(lo,-1)+np.diag(np.r_[0.,hi[:-1]],1)
    return expm(DT*g)

def build(grid,spacing):
    low=-.4-2*spacing
    count=round(.8/spacing)+5
    start=time.perf_counter()
    table=np.stack([transition(grid,low+j*spacing) for j in range(count)])
    reset=np.abs(grid-.30).argmin()+1
    table[:,0,:]=0.;table[:,0,reset]=1.
    seconds=time.perf_counter()-start
    return (table,low,spacing),dict(seconds=seconds,min_entry=float(table.min()),max_mass_error=float(abs(table.sum(2)-1).max()),bytes=table.nbytes,knots=count)

def curvature_bound(grid,spacing):
    d=SIGMA**2/2
    w,e,v=geometry(grid)
    # Include every neighboring support knot and use a common whole-range rate bound.
    max_length=max(w.max(),e.max())
    z=(.4+2*spacing)*max_length/d
    bernoulli_bound=1/exprel(-z)
    # bounds on sum_j rate*(h_j/D)^2, and on sum_j rate*(h_j/D)^4/16.
    J=2*bernoulli_bound/d
    J2=J*(max_length/(4*d))**2
    return 2*DT*J+math.sqrt(DT*J2)

def params(T):
    t=np.arange(T)
    x=np.stack([np.sin(.073*t)+.4*np.cos(.43*t),np.cos(.031*t)-.35*np.sin(.29*t),np.ones(T)],axis=1)
    theta=np.array([1.1,-.8,.15])
    return x,theta, (1+.3*np.sin(.19*t))/T

def run(func,grid,T,x,theta,read,data):
    k=len(grid)
    reset=np.abs(grid-.30).argmin()+1
    init=np.zeros(k+1);init[reset]=1.
    terminal=np.r_[.13,.06*np.sin(2.7*grid)]
    u=np.tanh(x@theta)
    mu=.4*u
    dmu=.4*(1-u*u)[:,None]*x
    state=np.empty((T+1,k+1));grad=np.empty(T);a=np.empty(k+1);loss=np.empty(1)
    arr,low,h=data if data is not None else (np.zeros((1,1,1)),0.,1.)
    rc=func(int(data is not None),k,T,grid,SIGMA,DT,int(reset),arr,len(arr),low,h,mu,read,terminal,init,state,grad,a,loss)
    if rc: raise RuntimeError(rc)
    return loss[0],grad@dmu,state,a,grad

def main(upstream):
    rng=np.random.default_rng(37592)
    rows=[];construction=[]
    with tempfile.TemporaryDirectory() as directory,threadpool_limits(1):
        func,compile_time=compile_lib(directory,upstream)
        for k in (12,48,96):
            grid=np.linspace(.015,1.30,k)
            tables={};info={}
            for h in (.05,.0125):
                tables[h],info[h]=build(grid,h)
                bound=curvature_bound(grid,h)
                info[h].update(atoms=k,spacing=h,curvature_l1_bound=bound,
                               one_step_l1_bound=bound*h*h/8,
                               one_step_drift_derivative_l1_bound=bound*h*9/8)
                construction.append(info[h])
            for T in (32,256,1024):
                x,theta,read=params(T)
                methods=[('banded',None),('coarse',tables[.05]),('fine',tables[.0125])]
                data={};clocks={k0:[] for k0,_ in methods}
                for rep in range(4):
                    for j in rng.permutation(len(methods)):
                        method,table=methods[j]
                        begin=time.perf_counter()
                        data[method]=run(func,grid,T,x,theta,read,table)
                        sec=time.perf_counter()-begin
                        if rep:clocks[method].append(sec)
                L0,g0,s0,a0,d0=data['banded']
                base_t=float(np.median(clocks['banded']))
                for key,table in methods:
                    L,g,s,a,d=data[key]
                    med=float(np.median(clocks[key]))
                    row=dict(method=key,atoms=k,steps=T,seconds=clocks[key],warm_median=med,
                             loss=float(L),theta_gradient=g.tolist(),max_state_l1_error=float(abs(s-s0).sum(1).max()),
                             max_firing_abs_error=float(abs(s[:,0]-s0[:,0]).max()),max_drift_gradient_error=float(abs(d-d0).max()),
                             theta_gradient_max_error=float(abs(g-g0).max()),initial_adjoint_max_error=float(abs(a-a0).max()),
                             absolute_loss_error=float(abs(L-L0)),max_mass_error=float(abs(s.sum(1)-1).max()),min_state=float(s.min()),warm_speedup=base_t/med)
                    if table is not None:
                        ib=info[table[2]]
                        row.update(full_table_and_one_sequence_seconds=ib['seconds']+med,
                                   sequence_value_bound=T*ib['one_step_l1_bound'],
                                   repeated_sequences_to_amortize=(math.ceil(ib['seconds']/(base_t-med)) if base_t>med else None))
                    if (k,T) in ((12,32),(48,256),(96,1024)):
                        direction=np.array([.52,-.70,.31]);eps=2e-5
                        f=lambda h:run(func,grid,T,x,theta+h*direction,read,table)[0]
                        fd=(f(-2*eps)-8*f(-eps)+8*f(eps)-f(2*eps))/(12*eps)
                        row.update(mixed_four_point_error=float(abs(fd-g@direction)))
                        assert row['mixed_four_point_error']<3e-8
                    assert row['max_mass_error']<1e-9 and row['min_state']>=-1e-13
                    if table is not None:assert row['max_state_l1_error']<row['sequence_value_bound']
                    rows.append(row)
    return dict(compile_seconds=compile_time,compiler=subprocess.check_output(['cc','--version'],text=True).splitlines()[0],
                machine=platform.machine(),cpu=next((s.split(':',1)[1].strip() for s in Path('/proc/cpuinfo').read_text().splitlines() if s.startswith('model name')),'unknown'),
                numpy=np.__version__,scipy=scipy.__version__,upstream_blob=SOURCE_SHA,construction=construction,rows=rows)
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('upstream',type=Path)
    print(json.dumps(main(parser.parse_args().upstream),indent=2,allow_nan=False))
