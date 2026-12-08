"""Raw FV tangents for a time-varying killed cohort against Volterra flow."""
import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np

from discounted_fv import b3

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from moving_boundary_volterra import Boundary, Model, integrated, solve


def killed_fv(model,boundary,directions,h,dt):
    count=round(model.length/h);steps=round(model.horizon/dt)
    if abs(count*h-model.length)>1e-12 or abs(steps*dt-model.horizon)>1e-12:
        raise ValueError("Aligned horizon and spatial corridor required")
    centers=(np.arange(count)+.5)*h
    mass,wp=b3(model.initial-boundary.value(0),centers,h)
    mass=mass.copy()
    tangent=-np.array([d.value(0) for d in directions])[:,None]*wp[None,:]
    total=np.zeros(2);dtotal=np.zeros((len(directions),2));D=.5*model.sigma**2;kill=2*D/h**2
    maximum_mass_error=0.;maximum_tangent_mass_error=0.
    for index in range(steps):
        t0=index*dt;t1=(index+1)*dt
        velocity=(boundary.value(t1)-boundary.value(t0))/dt
        dv=np.array([(d.value(t1)-d.value(t0))/dt for d in directions])
        beta=model.drift-velocity;plus=D/h**2+beta/(2*h);minus=D/h**2-beta/(2*h)
        if min(plus,minus)<0 or dt*(kill+max(plus,minus))>=1:
            raise ValueError("FV positivity gate")
        hits=dt*kill*mass[[0,-1]];dhits=dt*kill*tangent[:,[0,-1]]
        total+=hits;dtotal+=dhits
        flux=plus*mass[:-1]-minus*mass[1:]
        dflux=plus*tangent[:,:-1]-minus*tangent[:,1:]-(dv/(2*h))[:,None]*(mass[:-1]+mass[1:])[None,:]
        mass+=dt*np.concatenate((-flux[:1],flux[:-1]-flux[1:],flux[-1:]))
        tangent+=dt*np.concatenate((-dflux[:,:1],dflux[:,:-1]-dflux[:,1:],dflux[:,-1:]),axis=1)
        mass[[0,-1]]-=hits;tangent[:,[0,-1]]-=dhits
        maximum_mass_error=max(maximum_mass_error,abs(mass.sum()+total.sum()-1))
        maximum_tangent_mass_error=max(maximum_tangent_mass_error,float(np.max(abs(tangent.sum(1)+dtotal.sum(1)))))
    return dict(counts=total.tolist(),derivatives=dtotal.tolist(),maximum_mass_error=maximum_mass_error,
                maximum_tangent_mass_error=maximum_tangent_mass_error,
                initial_derivative_l1=float(abs(wp).sum()))


def main():
    started=time.perf_counter()
    model=Model(drift=-.5,sigma=.25,length=2.,initial=.2,reset=.2,delay=2.,horizon=1.)
    boundary=Boundary(offset=-.25,slope=.04,amplitude=.04,frequency=4.)
    directions=[Boundary(offset=1.,slope=0.,amplitude=0.,frequency=4.),
                Boundary(offset=0.,slope=1.,amplitude=0.,frequency=4.),
                Boundary(offset=0.,slope=0.,amplitude=1.,frequency=4.)]
    references=[]
    for dt in [.00125,.000625,.0003125]:
        derivatives=[]
        for direction in directions:
            result=solve(model,boundary,dt,direction)
            derivatives.append(integrated(result["tangent"],dt).tolist())
        references.append(dict(step=dt,counts=integrated(result["flow"],dt).tolist(),derivatives=derivatives))
    ref=np.array(references[-1]["derivatives"]);ref_counts=np.array(references[-1]["counts"])
    rows=[]
    for level in range(5):
        h=.05/2**level;dt=.0125/4**level
        result=killed_fv(model,boundary,directions,h,dt)
        rows.append(dict(level=level,h=h,dt=dt,**result,
            maximum_count_error=float(np.max(abs(np.array(result["counts"])-ref_counts))),
            maximum_derivative_error=float(np.max(abs(np.array(result["derivatives"])-ref)))))
    rng=np.random.default_rng(72813);h=.05;centers=(np.arange(40)+.5)*h;edges=np.arange(1,40)*h
    errors=[]
    for gap in rng.uniform(.2,1.8,40):
        u=rng.normal(size=40);_,wp=b3(gap,centers,h)
        z=abs((gap-edges)/h)
        b2=np.where(z<.5,.75-z*z,np.where(z<1.5,.5*(1.5-z)**2,0.))
        errors.append(abs(wp@u-b2@np.diff(u)/h))
    result=dict(scope="Single cohort stopped at its first typed exit; prescribed nonautonomous boundary; canonical FV coefficients. No release/reset occurs in this kernel qualification.",
        directions=["uniform_boundary_offset_including_initial_margin","boundary_velocity","curved_boundary_amplitude"],
        continuum_reference_refinement=references,finite_volume_refinement=rows,
        b3_quadratic_gradient_identity_max_error=max(errors),runtime_seconds=time.perf_counter()-started)
    root=Path(__file__).parent
    result["source_sha256"]={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),root/"discounted_fv.py",root.parent/"moving_boundary_volterra.py"]}
    (root/"NONAUTONOMOUS_RESULTS.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result,indent=2))


if __name__=="__main__":main()
