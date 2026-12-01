"""Exact hidden locations from the two terminal hit probabilities per grid point."""
import json
from pathlib import Path
import numpy as np
from hidden_terminal import BOUNDS,SEEDS,TRUE_W,X_TRAIN,features,generate


def binary_outputs(field,rates):
    u,v=np.exp(field).T[:,:,None]
    logp=-2*u*rates/(v+np.sqrt(v**2+2*rates))
    return np.exp(logp)


def field_from_probs(p,rates):
    ell=-np.log(p)
    yy=rates/ell
    slope=np.diff(yy,axis=1)[:,0]/np.diff(ell,axis=1)[:,0]
    u=(2*slope)**-.5
    v=(yy[:,0]-slope*ell[:,0])*u
    return np.log(np.column_stack([u,v]))


def from_secants(x,field):
    space=np.diff(x)
    assert np.allclose(space,space[0])
    second=np.diff(np.diff(field,axis=0)/space[:,None],axis=0)
    marks=np.flatnonzero(np.linalg.norm(second,axis=1)>1e-9)
    groups=np.split(marks,np.flatnonzero(np.diff(marks)>1)+1)
    k=[]
    for g in groups:
        # Row i of second is the change in secant at x[i+1]. A one-grid-point
        # kink leaves one nonzero change. An interior kink leaves two.
        if len(g)==1:
            k.append(x[g[0]+1])
        elif len(g)==2:
            a,b=np.linalg.norm(second[g],axis=1)
            k.append(x[g[1]+1]-space[0]*a/(a+b))
        else:
            raise ValueError("Overlapping curvature changes or insufficient precision")
    return np.array(k)


def main():
    rates=np.array([0.2,2.])
    checks=[]
    for seed in SEEDS:
        _,_,true_k=generate(seed,64)
        observed=binary_outputs(features(X_TRAIN,true_k) @ TRUE_W,rates)
        field=field_from_probs(observed,rates)
        recovered=from_secants(X_TRAIN,field)
        w=np.linalg.lstsq(features(X_TRAIN,recovered),field,rcond=None)[0]
        record=dict(seed=seed,measured_probabilities=observed.tolist(),recovered_knots=recovered.tolist(),
                    max_knot_error=float(np.max(abs(recovered-true_k))),max_weight_error=float(np.max(abs(w-TRUE_W))))
        assert max(record["max_knot_error"],record["max_weight_error"])<1e-8
        checks.append(record)
    Path(__file__).with_name("population_results.json").write_text(json.dumps(checks,indent=2)+"\n")
    print(max(r["max_knot_error"] for r in checks),max(r["max_weight_error"] for r in checks))


if __name__=="__main__":
    main()
