"""Independent analytic/PDE checks for full delayed-renewal sensitivities."""
from dataclasses import asdict, replace
import hashlib
import json
from pathlib import Path
import time

import numpy as np

from moving_boundary_volterra import (
    Model, Boundary, PiecewiseLinearBoundary, solve, source, rows, integrated, adjoint, general_adjoint,
    terminal_observations, affine_spectral_renewal, finite_volume,
)


def shifted(boundary,direction,amount):
    if direction.frequency != boundary.frequency:
        raise ValueError("This qualification uses a common sine basis")
    return replace(boundary,offset=boundary.offset+amount*direction.offset,
                   slope=boundary.slope+amount*direction.slope,
                   amplitude=boundary.amplitude+amount*direction.amplitude)


def summary(solution,model,boundary,step,direction=None):
    q=terminal_observations(solution,model,boundary,step,direction)
    return dict(exit_totals=integrated(solution["flow"],step).tolist(),
                exit_tangent=integrated(solution["tangent"],step).tolist(),
                observations=q["values"].tolist(),observation_tangent=q["tangent"].tolist(),
                minimum_exit_density=float(solution["flow"].min()))


def omitted_renewal_terms(solution,model,boundary,direction,step):
    n=solution["time"].size
    no_source=np.zeros((n,2));no_birth=np.zeros((n,2))
    for i in range(1,n):
        t=solution["time"][i];earlier=solution["time"][:i]
        h,dh=rows(t,earlier,model,boundary,direction)
        g,dg=source(t,earlier+model.delay,model.reset,model,boundary,direction)
        weights=np.full(i,step);weights[0]*=.5
        h*=weights[:,None,None]
        no_source[i]=solution["forcing"][i]-np.sum(weights[:,None]*dg*solution["flow"][:i,:1],axis=0)
        no_source[i]+=np.einsum("sij,sj->i",h,no_source[:i])
        k=h.copy();k[:,:,0]-=weights[:,None]*g
        no_birth[i]=solution["forcing"][i]+np.einsum("sij,sj->i",k,no_birth[:i])
    return dict(full=integrated(solution["tangent"],step).tolist(),
                omitted_reset_kernel_derivative=integrated(no_source,step).tolist(),
                omitted_birth_measure_derivative=integrated(no_birth,step).tolist())


def main():
    start=time.perf_counter();m=Model();b=Boundary()
    directions={
        "initial_boundary_offset":Boundary(offset=1.,slope=0.,amplitude=0.),
        "velocity":Boundary(offset=0.,slope=1.,amplitude=0.),
        "curvature":Boundary(offset=0.,slope=0.,amplitude=1.),
        "combined":Boundary(offset=.2,slope=-.15,amplitude=.3),
    }
    results={"model":asdict(m),"boundary":asdict(b),
             "scope":"General smooth moving finite corridor; typed lower-renewal/upper-escape law and C/R observations. This is not trained task evidence.",
             "analytic_affine":[],"refinement":[],"derivatives":[],"independent_pde":[]}
    affine=replace(b,amplitude=0.)
    for step in [.02,.01,.005]:
        v=solve(m,affine,step);spectral=affine_spectral_renewal(m,affine,step)
        results["analytic_affine"].append({"step":step,
            "maximum_density_difference":float(np.max(abs(v["flow"]-spectral))),
            "total_difference":(integrated(v["flow"],step)-integrated(spectral,step)).tolist()})
    for step in [.02,.01,.005,.0025]:
        v=solve(m,b,step,directions["initial_boundary_offset"])
        results["refinement"].append({"step":step,**summary(v,m,b,step,directions["initial_boundary_offset"])})
    step=.005
    for name,direction in directions.items():
        v=solve(m,b,step,direction,retain=True);q=terminal_observations(v,m,b,step,direction)
        entry={"name":name,"step":step,**summary(v,m,b,step,direction),"differences":[]}
        exact=np.concatenate((integrated(v["tangent"],step),q["tangent"]))
        adj=np.array([adjoint(v,step,(1.,0.)),adjoint(v,step,(0.,1.)),
                      q["direct"][0]+general_adjoint(v,q["cotangent"][:,:,0]),
                      q["direct"][1]+general_adjoint(v,q["cotangent"][:,:,1])])
        entry["tangent_adjoint_max_error"]=float(np.max(abs(exact-adj)))
        for epsilon in [1e-4,1e-5,1e-6]:
            bp,bm=shifted(b,direction,epsilon),shifted(b,direction,-epsilon)
            vp,vm=solve(m,bp,step),solve(m,bm,step)
            qp=terminal_observations(vp,m,bp,step)["values"]
            qm=terminal_observations(vm,m,bm,step)["values"]
            fd=np.concatenate((integrated(vp["flow"]-vm["flow"],step),qp-qm))/(2*epsilon)
            entry["differences"].append({"epsilon":epsilon,"fd":fd.tolist(),
                "maximum_error":float(np.max(abs(fd-exact)))})
        results["derivatives"].append(entry)
        if name=="initial_boundary_offset":
            results["omission_ablation"]=omitted_renewal_terms(v,m,b,direction,step)
    for cells,dt in [(100,.0002),(200,.00005),(400,.0000125)]:
        pde=finite_volume(m,b,cells,dt)
        results["independent_pde"].append({"cells":cells,"step":dt,**pde})
    epsilon=1.e-4
    plus=finite_volume(m,shifted(b,directions["initial_boundary_offset"],epsilon),200,.00005)
    minus=finite_volume(m,shifted(b,directions["initial_boundary_offset"],-epsilon),200,.00005)
    fp=np.array([plus["lower_events"],plus["escape"],*plus["observations"]])
    fm=np.array([minus["lower_events"],minus["escape"],*minus["observations"]])
    results["independent_pde_offset_derivative"]={"epsilon":epsilon,"cells":200,"step":.00005,
        "finite_difference":((fp-fm)/(2*epsilon)).tolist()}
    # Physical translation invariance checks a separately observable model law.
    shift=.137
    translated=replace(m,initial=m.initial+shift,reset=m.reset+shift)
    v0=solve(m,b,.01);v1=solve(translated,replace(b,offset=b.offset+shift),.01)
    results["physical_translation_density_error"]=float(np.max(abs(v0["flow"]-v1["flow"])))
    piecewise=PiecewiseLinearBoundary()
    pd=PiecewiseLinearBoundary(heights=(.3,.1,-.2,.4,.15,-.1))
    results["piecewise_linear"]={"boundary":asdict(piecewise),"refinement":[],"derivative":{}}
    for step in [.01,.005,.0025]:
        pv=solve(m,piecewise,step,pd)
        results["piecewise_linear"]["refinement"].append({"step":step,**summary(pv,m,piecewise,step,pd)})
    epsilon=1.e-5;step=.005
    bp=replace(piecewise,heights=tuple(np.array(piecewise.heights)+epsilon*np.array(pd.heights)))
    bm=replace(piecewise,heights=tuple(np.array(piecewise.heights)-epsilon*np.array(pd.heights)))
    pv=solve(m,piecewise,step,pd,retain=True);pp=solve(m,bp,step);pm=solve(m,bm,step)
    actual=integrated(pv["tangent"],step);fd=integrated(pp["flow"]-pm["flow"],step)/(2*epsilon)
    results["piecewise_linear"]["derivative"]={"tangent":actual.tolist(),"fd":fd.tolist(),
        "max_error":float(np.max(abs(actual-fd))),"lower_adjoint":adjoint(pv,step)}
    results["piecewise_linear"]["independent_pde"]=finite_volume(m,piecewise,200,.00005)
    results["runtime_seconds"]=time.perf_counter()-start
    root=Path(__file__).parent
    results["source_sha256"]={p.name:hashlib.sha256(p.read_bytes()).hexdigest()
        for p in [root/"moving_boundary_volterra.py",Path(__file__)]}
    (root/"MOVING_BOUNDARY_RESULTS.json").write_text(json.dumps(results,indent=2)+"\n")
    print(json.dumps(results,indent=2))


if __name__=="__main__":main()
