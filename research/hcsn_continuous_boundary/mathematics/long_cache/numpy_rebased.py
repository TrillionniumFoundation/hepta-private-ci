"""NumPy periodic-rebase candidate for actual scalar FV/B3/FIFO feedback.

This is a nonlinear finite-time numerical qualification, separate from
the half-line H-infinity theorem. Physical input knots are fixed across
all mesh refinements. The escape state is retained without renormalizing.
"""
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import sys
import time

import numpy as np

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'fv_adjoint'))
from full_network_adjoint import (D,DELAY,HIGH,KAPPA,LENGTH,LOW,MISSING,MU,R,
    RELAXATION,RESET,REWARD,SCALE,SPAN,DISCOUNT_DELAY,Grid)


def deposition(gap,h):
    coordinate=gap/h-.5
    base=math.floor(coordinate)
    f=coordinate-base
    weights=np.array([(1-f)**3,3*f**3-6*f*f+4,
                       -3*f**3+3*f*f+3*f+1,f**3])/6
    weights/=weights.sum()
    return np.arange(base-1,base+3),weights


def local(b,p,m,w,call,psi):
    H=math.exp(-KAPPA*(RESET-b))
    pg=H*(2-H)
    amplitude=MISSING/(MISSING+DISCOUNT_DELAY*(1-H)**2)
    intervention=REWARD/R*(b+D*KAPPA/R)
    reset_value=intervention+REWARD/(R*KAPPA)*(KAPPA*(RESET-b)+math.expm1(-KAPPA*(RESET-b)))
    C=p@call+(reset_value*w-intervention*m)/SCALE
    risk=amplitude*((p@psi)+pg*w)
    return C,risk


def simulate(base_drive,stage,level=0,b0=-.40,record_stride=8):
    grid=Grid(level);h,dt,N,m=grid.h,grid.dt,grid.cells,grid.ages
    repeats=4**level
    y=grid.centers
    call=REWARD/(R*KAPPA)*(KAPPA*y+np.expm1(-KAPPA*y))/SCALE
    H=np.exp(-KAPPA*y);psi=H*(2-H)
    b=float(b0);p=np.zeros(N)
    indices,weights=deposition(RESET-b,h);p[indices]=weights
    mass=weighted=escape=events=released=0.
    history=np.zeros(m);queue=0
    eta=math.exp(R*dt);wfirst=math.exp(-R*dt/2);wtail=math.exp(-R*(DELAY-dt/2))
    wait=np.exp(-R*(np.arange(m)+.5)*dt)
    killing=dt*2*D/h**2
    C,risk=local(b,p,mass,weighted,call,psi)
    rows=[[0.,base_drive[0],b,C,risk,mass,weighted,escape,events,released,int(stage[0])]]
    mass_error=0.;minimum=0.
    for coarse,bias in enumerate(base_drive):
        for _ in range(repeats):
            C,risk=local(b,p,mass,weighted,call,psi)
            drive=bias-.7*C+14.5*risk
            target=LOW+SPAN/(1+math.exp(-drive))
            velocity=RELAXATION*(target-b)
            newb=b+dt*velocity
            beta=MU-velocity
            plus=D/h**2+beta/(2*h);minus=D/h**2-beta/(2*h)
            flux=plus*p[:-1]-minus*p[1:]
            hit=killing*p[0];far=killing*p[-1]
            release=history[queue]
            history[queue]=hit;queue=(queue+1)%m
            p=p+dt*np.r_[-flux[0],flux[:-1]-flux[1:],flux[-1]]
            p[0]-=hit;p[-1]-=far
            indices,weights=deposition(RESET-newb,h)
            p[indices]+=release*weights
            mass+=hit-release
            weighted=eta*(weighted-wfirst*release)+wtail*hit
            if queue==0:
                # Fixed clock branch. FIFO order is canonical at wraparound.
                mass=float(history.sum())
                weighted=float(history@wait)
            escape+=far;events+=hit;released+=release;b=newb
            mass_error=max(mass_error,abs(p.sum()+mass+escape-1))
            minimum=min(minimum,float(p.min()),mass)
        if (coarse+1)%record_stride==0 or coarse==len(base_drive)-1:
            C,risk=local(b,p,mass,weighted,call,psi)
            rows.append([(coarse+1)*.0125,bias,b,C,risk,mass,weighted,escape,events,released,int(stage[coarse])])
    return dict(trace=np.array(rows),active_final=p,maximum_mass_error=mass_error,
        minimum_probability=minimum,final_boundary=b,event_count=events,released_mass=released,
        escaped_mass=escape,level=level,h=h,dt=dt,steps=len(base_drive)*repeats,
        input_base_steps=len(base_drive),physical_horizon=len(base_drive)*.0125)


def protocol(ramp_time):
    durations=[30.,float(ramp_time),20.,float(ramp_time),20.]
    counts=[round(t/.0125) for t in durations]
    low,high=-4.65,-3.75
    drive=np.r_[np.full(counts[0],low),
        low+(high-low)*np.arange(counts[1])/counts[1],
        np.full(counts[2],high),
        high-(high-low)*np.arange(counts[3])/counts[3],
        np.full(counts[4],low)]
    stage=np.repeat(np.arange(5),counts)
    return drive,stage


def crossing(trace,phase,level=-.2):
    row=trace[trace[:,10]==phase]
    y=row[:,2]-level
    changes=np.flatnonzero(y[:-1]*y[1:]<=0)
    if not len(changes): return None
    i=int(changes[0]);weight=-y[i]/(y[i+1]-y[i])
    return dict(criterion_boundary=level,time=float(row[i,0]+weight*(row[i+1,0]-row[i,0])),
                bias=float(row[i,1]+weight*(row[i+1,1]-row[i,1])))


def independent_oracle_check():
    path=ROOT.parent/'fv_adjoint'/'source_matched_numpy_oracle.py'
    spec=importlib.util.spec_from_file_location('hysteresis_dense_oracle',path)
    oracle=importlib.util.module_from_spec(spec);sys.modules[spec.name]=oracle;spec.loader.exec_module(oracle)
    drive=-4.3+.3*np.sin(np.arange(240)*.0125*2)
    fast=simulate(drive,np.zeros(240),b0=-.25,record_stride=1)
    grid=oracle.Grid();b=np.array(-.25);p=oracle.deposit(b,grid=grid)
    age=np.zeros(grid.age_cells);escape=np.array(0.);events=0.
    errors=[]
    for index,bias in enumerate(drive):
        call,psi,amplitude,ca,ra=oracle._phase_fields(b,'qvi',grid)
        C=p@call+age@ca;risk=amplitude*(p@psi)+age@ra
        v=1.5*(-.45+.4/(1+np.exp(-(bias-.7*C+14.5*risk)))-b)
        p,age,escape,hit=oracle.law_step_dense(p,age,escape,b,v,grid=grid)
        b=b+grid.dt*v;events+=hit
        values=np.array([b,age.sum(),age@np.exp(-R*grid.remaining),escape,events])
        ref=fast['trace'][index+1,[2,5,6,7,8]]
        errors.append(float(np.max(abs(values-ref))))
    err=max(max(errors),float(np.max(abs(p-fast['active_final']))))
    assert err<2e-12
    return dict(horizon=3.,steps=240,maximum_state_observation_error=err,
                dense_oracle_sha256=hashlib.sha256(path.read_bytes()).hexdigest())


def main():
    started=time.perf_counter()
    check=independent_oracle_check()
    print(json.dumps(dict(stage='independent_full_age',**check)),flush=True)
    outputs=[]
    for ramp in [60,120]:
        drive,stage=protocol(ramp)
        for level in range(3):
            tic=time.perf_counter();result=simulate(drive,stage,level)
            trace=result.pop('trace');result.pop('active_final')
            name=f'FV_HYSTERESIS_RAMP{ramp}_LEVEL{level}.npz'
            np.savez_compressed(ROOT/name,trace=trace,
                columns=np.array(['time','bias','boundary','call','risk','age_mass','age_weight','escape','events','released','stage']))
            result.update(ramp_time=ramp,ramp_rate=.9/ramp,trace_file=name,
                trace_sha256=hashlib.sha256((ROOT/name).read_bytes()).hexdigest(),
                up_crossing=crossing(trace,1),down_crossing=crossing(trace,3),
                runtime_seconds=time.perf_counter()-tic,
                post_warmup_boundary=float(trace[np.argmin(abs(trace[:,0]-30)),2]),
                approximate_loop_integral=float(np.trapezoid(trace[:,2],trace[:,1])))
            if result['up_crossing'] is None or result['down_crossing'] is None:
                raise ArithmeticError('A declared bias sweep did not cross the reported boundary criterion')
            result['crossing_bias_gap']=result['up_crossing']['bias']-result['down_crossing']['bias']
            assert result['maximum_mass_error']<1e-10 and result['minimum_probability']>=-1e-12
            outputs.append(result)
            print(json.dumps(result),flush=True)
    comparisons=[]
    for ramp in [60,120]:
        group=[row for row in outputs if row['ramp_time']==ramp]
        finest=np.load(ROOT/group[-1]['trace_file'])['trace']
        for row in group[:-1]:
            trace=np.load(ROOT/row['trace_file'])['trace']
            assert np.array_equal(trace[:,0],finest[:,0]) and np.array_equal(trace[:,1],finest[:,1])
            comparisons.append(dict(ramp_time=ramp,level=row['level'],reference_level=2,
                maximum_sampled_boundary_difference=float(np.max(abs(trace[:,2]-finest[:,2]))),
                up_crossing_bias_difference=abs(row['up_crossing']['bias']-group[-1]['up_crossing']['bias']),
                down_crossing_bias_difference=abs(row['down_crossing']['bias']-group[-1]['down_crossing']['bias'])))
    report=dict(schema='hcsn.actual-fv-fifo-nonlinear-hysteresis.v1',
        scope='One-cell subnetwork with actual centered FV/B3/exact FIFO law and canonical C/R fields, gains .7/14.5, no self-link, a fixed physical ZOH drive. Nonlinear finite-time numerical hysteresis; no nonlinear Lyapunov theorem or equilibrium convergence certificate.',
        protocol=dict(bias_low=-4.65,bias_high=-3.75,warmup=30.,high_hold=20.,final_low_hold=20.,
            ramp_times=[60.,120.],initial_boundary=-.4,input_physical_step=.0125,record_physical_step=.1,
            reset=.2,refractory_delay=.1,upper_corridor_length=2.,upper_escape='Permanent; not reflected or renormalized'),
        fold_bias_reference=dict(lower=-4.3773707179,upper=-3.9920377774,
            interpretation='Continuous half-line stationary fold locations; separate from dynamic crossing of boundary=-.2 and from the finite-grid model'),
        independent_dense_age_check=check,runs=outputs,refinement_vs_finest=comparisons,
        runtime_seconds=time.perf_counter()-started,
        source_sha256={str(p.relative_to(ROOT.parent)):hashlib.sha256(p.read_bytes()).hexdigest()
            for p in [Path(__file__),ROOT.parent/'fv_adjoint'/'full_network_adjoint.py']})
    (ROOT/'FV_HYSTERESIS_RESULTS.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(stage='complete',runtime_seconds=report['runtime_seconds'],refinement=comparisons),indent=2),flush=True)


if __name__=='__main__':main()
