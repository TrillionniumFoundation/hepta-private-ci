"""Sparse method of steps for present/delayed live states and event counts.

The refractory duration and reset law are fixed. Drift or event rate may
switch at arbitrary declared times. Segment parameters are external controls.
"""
import argparse
from bisect import bisect_right
from fractions import Fraction
from functools import lru_cache
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import time

import numpy as np
from scipy.integrate import solve_ivp
from scipy.sparse import bmat, coo_matrix, csr_matrix
from scipy.sparse.linalg import expm_multiply
from scipy.special import gammainc, gammaln
from threadpoolctl import threadpool_limits

from generator_control import fv_generator, source_weights_on_fv
from renewal_control import reset_weights


def frac(x):
    return Fraction(str(x))


def model_blocks(k, par):
    if k==1:
        return np.array([[-par]]),np.array([par]),np.array([[-1.]]),np.array([1.]),np.ones(1)
    full,d=fv_generator(k,par)
    return full[:-1,:-1],full[:-1,-1],d[:-1,:-1],d[:-1,-1],reset_weights(k,.30)[0]


def starting(k):
    return np.ones(1) if k==1 else source_weights_on_fv(k)[:-1]


def zero_state(k, tau, params):
    width=k+1
    v=np.zeros((len(params)+1,1,width))
    v[0,0,:k]=starting(k)
    return {'k':k,'tau':str(frac(tau)),'time':'0','params':list(params),
            'schedule':[['0',0]],'v':v}


def write_state(path,state):
    obj=dict(state,v=state['v'].tolist())
    path.write_text(json.dumps(obj,separators=(',',':'),allow_nan=False))


def read_state(path):
    s=json.loads(path.read_text())
    s['v']=np.asarray(s['v'],dtype=float)
    return s


@lru_cache(maxsize=64)
def templates(k, par):
    q, a, dq, da, reset = model_blocks(k, par)
    width = k+1
    blocks = []
    for generator, sink in ((q, a), (dq, da)):
        diag = np.zeros((width, width))
        diag[:k, :k] = generator.T
        diag[-1, :k] = sink
        inflow = np.zeros_like(diag)
        inflow[:k, :k] = np.outer(reset, sink)
        blocks.append((coo_matrix(diag), coo_matrix(inflow)))
    return blocks


def segment_matrix(k, selected, params):
    # Construct only nonzero diagonal and adjacent population blocks.
    width, count = k+1, len(params)
    order = width*len(selected)
    fragments = [([], [], []) for _ in range(count+1)]
    def insert(group, row, column, block):
        rr, cc, vv = fragments[group]
        rr.append(block.row + row*width)
        cc.append(block.col + column*width)
        vv.append(block.data)
    for j, regime in enumerate(selected):
        values, sensitivities = templates(k, params[regime])
        for group, (diag, inflow) in ((0, values), (regime+1, sensitivities)):
            insert(group, j, j, diag)
            if j:
                insert(group, j-1, j, inflow)
    sparse = []
    for rr, cc, vv in fragments:
        if vv:
            mat = coo_matrix((np.concatenate(vv), (np.concatenate(rr), np.concatenate(cc))),
                             shape=(order, order)).tocsr()
        else:
            mat = csr_matrix((order, order))
        sparse.append(mat)
    aug = [[None]*(1+count) for _ in range(1+count)]
    for i in range(1+count):
        aug[i][i] = sparse[0]
        if i:
            aug[i][0] = sparse[i]
    return bmat(aug, format='csr')


def advance(state, end, additions=()):
    k,tau,t=state['k'],frac(state['tau']),frac(state['time'])
    stop=frac(end)
    history=[(frac(s),reg) for s,reg in state['schedule']]
    for clock,reg in additions:
        stamp=frac(clock)
        if not (t<=stamp<stop and stamp>history[-1][0] and 0<=reg<len(state['params'])):
            raise ValueError('new controls must arrive at or after the saved clock')
        history.append((stamp,reg))
    if stop<t:
        raise ValueError('time moved backward')
    times=[s for s,reg in history]
    cuts={t,stop}
    for s,reg in history:
        for j in range(int(stop/tau)+1):
            u=s+j*tau
            if t<u<stop:
                cuts.add(u)
    v=state['v']
    def grow(arr,clock):
        blocks=int(clock/tau)+1
        if arr.shape[1]==blocks:
            return arr
        if arr.shape[1]+1!=blocks:
            raise ValueError('missed delay activation')
        z=np.zeros((arr.shape[0],1,k+1))
        z[0,0,:k]=starting(k)
        return np.concatenate((arr,z),axis=1)
    moments=sorted(cuts)
    for lo,hi in zip(moments,moments[1:]):
        v=grow(v,lo)
        mid=(lo+hi)/2
        selected=[history[bisect_right(times,mid-j*tau)-1][1] for j in range(v.shape[1])]
        operator=segment_matrix(k,selected,state['params'])
        v=expm_multiply(float(hi-lo)*operator,v.ravel()).reshape(v.shape)
    state['v']=grow(v,stop)
    state['schedule']=[[str(s),reg] for s,reg in history]
    state['time']=str(stop)
    return state


def observe(state):
    v=state['v']
    live=v[:,0,:-1].sum(1)
    events=v[:,0,-1]
    old=v[:,1,-1] if v.shape[1]>1 else np.zeros(len(v))
    return np.stack((live,events,events-old),axis=1)


def gamma_oracle(t,tau,rate):
    def sums(end):
        out,der=0.,0.
        for j in range(1,math.floor(end/tau)+2):
            active=end-(j-1)*tau
            if active<=0:
                continue
            x=rate*active
            out+=gammainc(j,x)
            der+=active*math.exp(-x+(j-1)*math.log(x)-gammaln(j))
        return np.array([out,der])
    total=sums(t)
    refractory=total-sums(t-tau)
    return np.stack((np.array([1.,0.])-refractory,total,refractory),axis=1)


def independent_dde(k,tau,params,schedule,end=1.):
    # Positive-rate delayed flux from earlier dense DOP853 interpolation.
    # No temporarily stacked live coordinates are used in this solver.
    starts=[float(s) for s,j in schedule]
    tau=float(tau)
    cuts=sorted(set(round(s+j*tau,14) for s in starts for j in range(int(end/tau)+1)
                    if 0<=round(s+j*tau,14)<end)|{end})
    history,ends=[],[]
    y=np.r_[starting(k),0.]
    def prior(s):
        i=min(np.searchsorted(ends,s-1e-13),len(ends)-1)
        return history[i](s)
    for lo,hi in zip(cuts,cuts[1:]):
        mid=(lo+hi)/2
        idx=bisect_right(starts,mid)-1
        q,a,_,_,reset=model_blocks(k,params[schedule[idx][1]])
        has_past=(mid>tau)
        if has_past:
            idx_old=bisect_right(starts,mid-tau)-1
            old_absorption=model_blocks(k,params[schedule[idx_old][1]])[1]
        def rhs(t,u):
            reinjection=float(prior(max(t-tau,0.))[:-1]@old_absorption) if has_past else 0.
            return np.r_[u[:-1]@q + reinjection*reset,u[:-1]@a]
        ode=solve_ivp(rhs,(lo,hi),y,method='DOP853',atol=1e-13,rtol=2e-12,dense_output=True)
        if not ode.success:
            raise RuntimeError(ode.message)
        y=ode.y[:,-1]
        history.append(ode.sol)
        ends.append(hi)
    return np.array([y[:-1].sum(),y[-1],y[-1]-prior(end-tau)[-1]])


def evaluate():
    scalars=[]
    for t in (.2,.8,3.2,6.4,12.8):
        start=time.perf_counter()
        s=advance(zero_state(1,.2,[1.7]),t)
        duration=time.perf_counter()-start
        value=observe(s)
        truth=gamma_oracle(t,.2,1.7)
        scalars.append(dict(horizon=t,seconds=duration,slots=s['v'].shape[1],
                            primal_payload_bytes=s['v'][0].nbytes,primal_and_sensitivity_bytes=s['v'].nbytes,
                            value=value.tolist(),analytic=truth.tolist(),max_abs=float(abs(value-truth).max())))
    schedule=[(0.,0),(.37,1),(.82,0)]
    params=[.2,-.28]
    cases=[]
    receipts=[]
    for k in (12,24):
        full=advance(zero_state(k,.25,params),1.,schedule[1:])
        out=observe(full)
        dde=independent_dde(k,.25,params,schedule)
        eps=3e-5
        fd=[]
        for off in eps*np.eye(2):
            f=lambda m:independent_dde(k,.25,np.array(params)+m*off,schedule)
            fd.append((f(-2)-8*f(-1)+8*f(1)-f(2))/(12*eps))
        partial=advance(zero_state(k,.25,params),.43,schedule[1:2])
        # The worker gets the future control only as a command-line argument.
        with tempfile.TemporaryDirectory() as temp:
            checkpoint,terminal=Path(temp)/'prior.json',Path(temp)/'future.json'
            write_state(checkpoint,partial)
            before=hashlib.sha256(checkpoint.read_bytes()).hexdigest()
            subprocess.run([sys.executable,str(Path(__file__).resolve()),'--restart',str(checkpoint),'--output',str(terminal),
                            '--next-controls',json.dumps(schedule[2:]),'--until','1.0'],check=True)
            continued=read_state(terminal)
            cold=float(np.max(np.abs(full['v']-continued['v'])))
            receipts.append(dict(atoms=k,snapshot_sha256=before,bytes=checkpoint.stat().st_size,
                                 known_control_entries=len(partial['schedule']),cold_state_max_abs=cold))
        cases.append(dict(atoms=k,parameters=params,external_schedule=schedule,
                          rows='primal then two operating-point derivatives; columns live mass, mean count, refractory mass',
                          ladder=out.tolist(),dop853=dde.tolist(),dop853_fd=np.array(fd).tolist(),
                          max_primal_error=float(abs(out[0]-dde).max()),max_derivative_error=float(abs(out[1:]-fd).max()),
                          mass_balance=float(abs(out[0,0]+out[0,2]-1)),derivative_balance=float(abs(out[1:,0]+out[1:,2]).max())))
    assert max(c['max_abs'] for c in scalars)<1e-11
    assert max(c['max_primal_error'] for c in cases)<1e-9
    assert max(c['max_derivative_error'] for c in cases)<1e-7
    assert max(c['cold_state_max_abs'] for c in receipts)<1e-9
    return dict(scalar_gamma=scalars,switched_spatial=cases,cold_receipts=receipts,
                source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',required=True,type=Path)
    parser.add_argument('--restart',type=Path)
    parser.add_argument('--next-controls')
    parser.add_argument('--until')
    args=parser.parse_args()
    with threadpool_limits(limits=1):
        if args.restart:
            write_state(args.output,advance(read_state(args.restart),args.until,json.loads(args.next_controls)))
        else:
            result=evaluate()
            with args.output.open('x') as out:
                json.dump(result,out,indent=2,allow_nan=False)
                out.write('\n')
