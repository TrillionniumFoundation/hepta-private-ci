"""Numerical checks for an actual B3/FIFO gradient-convergence subclass."""
from dataclasses import asdict
import hashlib
import json
import math
from pathlib import Path
import time

import numpy as np

from discounted_fv import Contract, b3, fields, discrete, continuous


def unrolled(boundary,laplace,h,dt,horizon=40.,c=Contract()):
    n=round(c.length/h);m=round(c.delay/dt);steps=round(horizon/dt)
    centers=(np.arange(n)+.5)*h
    w,wp=b3(c.reset-boundary,centers,h)
    wi,wpi=b3(c.initial-boundary,centers,h)
    active=wi.copy();da=-wpi.copy();age=np.zeros(m);dg=np.zeros(m)
    fa,df,ga,dgf=fields(centers,(np.arange(m)+.5)*dt,boundary,c)
    D=.5*c.sigma**2;plus=D/h**2+c.drift/(2*h);minus=D/h**2-c.drift/(2*h);kill=2*D/h**2
    values=np.zeros(4);derivatives=np.zeros(4)
    for step in range(steps):
        clock=math.exp(-laplace*step*dt)
        values[2:]+=dt*clock*(active@fa+age@ga)
        derivatives[2:]+=dt*clock*(da@fa+active@df+dg@ga+age@dgf)
        hit=dt*kill*active[[0,-1]];dhit=dt*kill*da[[0,-1]]
        values[:2]+=clock*math.exp(-laplace*dt)*hit
        derivatives[:2]+=clock*math.exp(-laplace*dt)*dhit
        flux=plus*active[:-1]-minus*active[1:];dflux=plus*da[:-1]-minus*da[1:]
        active+=dt*np.concatenate((-flux[:1],flux[:-1]-flux[1:],flux[-1:]))
        da+=dt*np.concatenate((-dflux[:1],dflux[:-1]-dflux[1:],dflux[-1:]))
        active[[0,-1]]-=hit;da[[0,-1]]-=dhit
        active+=age[0]*w;da+=dg[0]*w-age[0]*wp
        age=np.concatenate((age[1:],[hit[0]]));dg=np.concatenate((dg[1:],[dhit[0]]))
    return values,derivatives


def main():
    started=time.perf_counter();c=Contract();cases=[];refinement=[]
    boundaries=[-.4,-.25,-.075];discounts=[.3,.5,.7,1.4]
    # Include the QVI resonance s=r=.5; the numerical BVP has no artificial pole.
    continuous_cases={(b,s):continuous(b,s,c) for b in boundaries for s in discounts}
    for level in range(5):
        h=.05/2**level;dt=.0125/4**level;maximum_value=maximum_gradient=0.
        for b in boundaries:
            for s in discounts:
                exact=continuous_cases[b,s];fv=discrete(b,s,h,dt,c)
                e0=float(np.max(abs(fv["values"]-exact["values"])))
                e1=float(np.max(abs(fv["derivative"]-exact["derivative"])))
                cases.append(dict(level=level,boundary=b,laplace=s,h=h,dt=dt,
                    continuum_values=exact["values"].tolist(),continuum_derivative=exact["derivative"].tolist(),
                    discrete_values=fv["values"].tolist(),discrete_derivative=fv["derivative"].tolist(),
                    max_value_error=e0,max_derivative_error=e1,
                    reset_derivative_l1=fv["reset_weights"][1]["derivative_l1"]))
                maximum_value=max(maximum_value,e0);maximum_gradient=max(maximum_gradient,e1)
        refinement.append(dict(level=level,h=h,dt=dt,maximum_value_error=maximum_value,
                               maximum_derivative_error=maximum_gradient))
    differences=[]
    for b,s in [(-.25,.7),(-.075,.5),(-.4,1.4)]:
        fv=discrete(b,s,.025,.003125,c);eps=1e-6
        fd=(discrete(b+eps,s,.025,.003125,c)["values"]-discrete(b-eps,s,.025,.003125,c)["values"])/(2*eps)
        differences.append(dict(boundary=b,laplace=s,epsilon=eps,max_error=float(np.max(abs(fd-fv["derivative"])))))
    # Uniform phase within a cell rules out convergence only at a lucky mesh alignment.
    phase_checks=[]
    for level in range(5):
        h=.05/2**level;dt=.0125/4**level;errors=[]
        for phase in [0.,.11,.49,.5,.91]:
            b=-.25+phase*h;fv=discrete(b,.7,h,dt,c);exact=continuous(b,.7,c)
            errors.append(float(np.max(abs(fv["derivative"]-exact["derivative"]))))
        phase_checks.append(dict(level=level,maximum_gradient_error=max(errors),errors=errors))
    fv=discrete(-.25,.7,.05,.0125,c);uv,ud=unrolled(-.25,.7,.05,.0125,c=c)
    result=dict(scope="Whole-life discounted observables for a constant prescribed boundary; canonical centered FV, B3 initial/reset and exact FIFO. This is not the full time-varying feedback adjoint theorem.",
        contract=asdict(c),outputs=["discounted_lower_event_count","discounted_upper_escape","discounted_call_occupation","discounted_risk_occupation"],
        refinement=refinement,cases=cases,directional_differences=differences,mesh_phase_checks=phase_checks,
        unrolled_check=dict(h=.05,dt=.0125,horizon=40.,value_error=float(np.max(abs(uv-fv["values"]))),
            derivative_error=float(np.max(abs(ud-fv["derivative"]))),values=uv.tolist(),derivatives=ud.tolist()),
        runtime_seconds=time.perf_counter()-started)
    root=Path(__file__).parent
    result["source_sha256"]={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in [root/"discounted_fv.py",Path(__file__)]}
    (root/"RESULTS.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({key:result[key] for key in ["refinement","directional_differences","mesh_phase_checks","unrolled_check","runtime_seconds"]},indent=2))


if __name__=="__main__":main()
