"""Actual FV/B3/FIFO strong-state reset tangents before/after one delay.

The wall is prescribed constant, not closed-loop. Initial age packets
concentrate as the mesh is refined. This tests the short-time obstruction
and the eventual smoothing mechanism, not nonlinear attraction by itself.
"""
import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'fv_adjoint'))
from discounted_fv import b3
from full_network_adjoint import Grid, D, MU, DELAY


def simulate(level,horizon,gap=.3,tangent=True):
    grid=Grid(level);h,dt,n,m=grid.h,grid.dt,grid.cells,grid.ages
    steps=round(horizon/dt);assert abs(steps*dt-horizon)<1e-12
    if horizon<DELAY:
        initial_slot=steps-1
    else:
        initial_slot=m-1
    p=np.zeros(n);dp=np.zeros(n);age=np.zeros(m);dage=np.zeros(m)
    age[initial_slot]=1.
    weights,weights_g=b3(gap,grid.centers,h)
    plus=D/h**2+MU/(2*h);minus=D/h**2-MU/(2*h)
    kill=2*D*dt/h**2
    assert min(plus,minus)>0 and dt*(3*D/h**2+abs(MU)/(2*h))<1
    escape=descape=events=release_total=0.;mass_error=0.;mass_tangent_error=0.;minimum=0.
    latest_release=latest_birth_geometry=0.
    for tick in range(steps):
        slot=tick%m
        release=age[slot];drelease=dage[slot]
        flux=plus*p[:-1]-minus*p[1:]
        hit=kill*p[0];far=kill*p[-1]
        newp=p+dt*np.r_[-flux[0],flux[:-1]-flux[1:],flux[-1]]
        newp[0]-=hit;newp[-1]-=far
        newp+=release*weights
        if tangent:
            dflux=plus*dp[:-1]-minus*dp[1:]
            dhit=kill*dp[0];dfar=kill*dp[-1]
            newdp=dp+dt*np.r_[-dflux[0],dflux[:-1]-dflux[1:],dflux[-1]]
            newdp[0]-=dhit;newdp[-1]-=dfar
            newdp+=drelease*weights+release*weights_g
            dp=newdp;dage[slot]=dhit;descape+=dfar
        age[slot]=hit;p=newp;escape+=far;events+=hit;release_total+=release
        latest_release=release
        latest_birth_geometry=release*float(np.abs(weights_g).sum())
        if (tick+1)%m==0 or tick==steps-1:
            mass_error=max(mass_error,abs(p.sum()+age.sum()+escape-1))
            mass_tangent_error=max(mass_tangent_error,abs(dp.sum()+dage.sum()+descape))
            minimum=min(minimum,float(p.min()),float(age.min()),escape)
    state=np.r_[p,age,escape];derivative=np.r_[dp,dage,descape]
    row=dict(level=level,h=h,dt=dt,active_cells=n,age_bins=m,horizon=horizon,
        steps=steps,initial_age_bin=initial_slot,initial_age_remaining_midpoint=(initial_slot+.5)*dt,
        final_fifo_next_slot=steps%m,
        initial_age_mass=1.,state_tangent_l1=float(np.abs(derivative).sum()),
        state_tangent_weighted_l1=float(np.abs(dp)@np.exp(8*grid.centers)+np.abs(dage).sum()+abs(descape)),
        newest_release_mass=latest_release,newest_birth_geometry_l1=latest_birth_geometry,
        events=events,released_mass=release_total,escaped_mass=escape,
        maximum_checked_mass_error=mass_error,maximum_checked_mass_tangent_error=mass_tangent_error,
        minimum_checked_probability=minimum)
    assert mass_error<1e-10 and mass_tangent_error<1e-8 and minimum>=-1e-12
    return row,state,derivative


def main():
    began=time.perf_counter();rows=[];raw={}
    for horizon in [.05,.15,.35]:
        for level in range(6):
            row,state,derivative=simulate(level,horizon)
            if horizon<DELAY:assert abs(row['state_tangent_l1']*row['h']-1.5)<1e-8
            prefix=f't{round(100*horizon):02d}_l{level}'
            raw[prefix+'_state']=state
            raw[prefix+'_derivative']=derivative
            rows.append(row)
        print(json.dumps(dict(horizon=horizon,coarse=rows[-6]['state_tangent_l1'],
            finest=rows[-1]['state_tangent_l1'],finest_release=rows[-1]['released_mass'],
            finest_new_geometry=rows[-1]['newest_birth_geometry_l1'])),flush=True)
    fd=[]
    for horizon in [.05,.15,.35]:
        row,state,gradient=simulate(2,horizon)
        eps=1e-7
        _,plus,_=simulate(2,horizon,.3+eps,False)
        _,minus,_=simulate(2,horizon,.3-eps,False)
        discrepancy=float(np.max(abs((plus-minus)/(2*eps)-gradient)))
        assert discrepancy<1e-7
        prefix=f'fd_t{round(100*horizon):02d}_l2'
        raw[prefix+'_plus']=plus
        raw[prefix+'_minus']=minus
        raw[prefix+'_gradient']=gradient
        fd.append(dict(level=2,horizon=horizon,epsilon=eps,all_state_component_max_error=discrepancy))
    raw_path=ROOT/'EVENTUAL_SMOOTHING_STATES.npz'
    np.savez_compressed(raw_path,**raw)
    result=dict(schema='hcsn.actual-fv-eventual-reset-smoothing.v2',success=True,
        scope='Prescribed constant wall; actual centered FV/B3/full FIFO, with permanent finite-upper escape retained. Mesh-concentrating initial age packets. Strong-state tangent norm diverges before one delay and settles after delay; this is mechanism qualification, not a numerical proof of local nonlinear attraction.',
        initial_law='Unit mass in one initial refractory bin; no active mass. The packet is released on the last tick for T=.05, or at tau=.1 for T>.1.',
        reset_gap=.3,weight_exponent=8.,delay=DELAY,runs=rows,finite_differences=fd,
        raw_arrays=dict(file=raw_path.name,sha256=hashlib.sha256(raw_path.read_bytes()).hexdigest(),
            arrays=len(raw),layout='Active cell masses, raw circular FIFO masses, permanent upper escape mass; derivatives use the same layout. The next FIFO slot at final time is given by final_fifo_next_slot.'),
        runtime_seconds=time.perf_counter()-began,
        source_sha256={str(p.relative_to(ROOT.parent)):hashlib.sha256(p.read_bytes()).hexdigest()
            for p in [Path(__file__),ROOT.parent/'fv_adjoint'/'discounted_fv.py',ROOT.parent/'fv_adjoint'/'full_network_adjoint.py']})
    (ROOT/'EVENTUAL_SMOOTHING_RESULTS.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(dict(success=True,runtime_seconds=result['runtime_seconds'],finite_differences=fd)),flush=True)


if __name__=='__main__':main()
