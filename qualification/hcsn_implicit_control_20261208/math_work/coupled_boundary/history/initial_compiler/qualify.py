"""Qualification of the same-step four-cell endogenous-boundary layer."""
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import time

import numpy as np

from layer import Cell,Layer,QVI
import oracle


HERE=Path(__file__).resolve().parent


def fixture():
    params=[(-.2,.6,.3,1.,.5,.8,4.,.05),
            (-.15,.5,.4,1.2,.6,1.,5.,.04),
            (-.3,.8,.25,.8,-1.,.6,4.5,.08),
            (-.1,.4,.35,1.1,.7,.9,5.,.06)]
    cells=[]
    for mu,sigma,r,q,a,delay,limit,floor in params:
        contract=QVI.Contract(drift=mu,volatility=sigma,discount=r,reward_slope=q,
                              reset_cost=.2,reset_level=a,delay=delay)
        cells.append(Cell(contract,np.array([-3.,-1.2,-.5,0.,.5,1.5]),
                          np.array([delay/3,2*delay/3,delay]),limit,floor))
    layer=Layer(cells)
    gains=np.array([[.12,.10],[-.13,.08],[.08,-.12],[-.10,-.10]])/layer.value_control_bounds
    links=np.array([[0.,1.2,0.,0.],[.025,0.,.04,0.],[.05,0.,0.,-.12],[0.,0.,.08,0.]])
    return layer,gains,links


def flatten_result(result):
    return np.r_[result["control"],result["boundary"],result["observables"].ravel()]


def convert(v):
    if isinstance(v,np.ndarray):return v.tolist()
    if isinstance(v,(np.integer,np.floating)):return v.item()
    if isinstance(v,dict):return {k:convert(x) for k,x in v.items()}
    if isinstance(v,(list,tuple)):return [convert(x) for x in v]
    return v


def qualify():
    started=time.perf_counter()
    rng=np.random.default_rng(128042)
    layer,gains,links=fixture()
    floors=np.array([c.minimum_cost for c in layer.cells])
    domain=layer.domain(gains,links)
    assert domain["unweighted_row_bound"]>1
    assert domain["contraction"]<1
    rows=[]
    max_primal,max_gradient=0.,0.
    drives=[np.array([-2.,-.5,-3.,1.]),np.zeros(4),np.array([1.5,2.,.5,-1.5])]
    for drive in drives:
        for law_id in range(2):
            laws=tuple(rng.dirichlet(np.full(n,2.)) if law_id==0 else np.full(n,1/n) for n in layer.state_sizes)
            result=layer.solve(drive,laws,gains,links)
            reference=oracle.solve(layer.cells,drive,laws,gains,links,floors)
            error=float(np.max(abs(flatten_result(result)-flatten_result(reference))))
            max_primal=max(max_primal,error)
            assert error<=3e-10
            cot=rng.normal(size=16);cot/=np.linalg.norm(cot)
            derivative=layer.adjoint(result,cot[:4],cot[4:8],cot[8:].reshape(4,2))
            directions=[]
            for direction_id in range(10):
                d={"drive":np.zeros(4),"gains":np.zeros((4,2)),"links":np.zeros((4,4)),
                   "laws":[np.zeros(n) for n in layer.state_sizes],"minimum_costs":np.zeros(4)}
                chosen=("drive","gains","links","laws","minimum_costs")[direction_id] if direction_id<5 else None
                for key in ("drive","gains","links","minimum_costs"):
                    if chosen is None or key==chosen:d[key]=rng.normal(size=d[key].shape)
                if chosen is None or chosen=="laws":
                    for j in range(4):
                        d["laws"][j]=rng.normal(size=layer.state_sizes[j]);d["laws"][j]-=d["laws"][j].mean()
                norm=np.sqrt(sum(float(np.sum(d[k]**2)) for k in ("drive","gains","links","minimum_costs"))
                             +sum(float(np.sum(v*v)) for v in d["laws"]))
                for key in ("drive","gains","links","minimum_costs"):d[key]/=norm
                d["laws"]=[v/norm for v in d["laws"]]
                analytic=sum(float(np.sum(derivative[k]*d[k])) for k in ("drive","gains","links","minimum_costs"))
                analytic+=sum(float(a@b) for a,b in zip(derivative["laws"],d["laws"]))
                checks=[]
                for h in (1e-4,3e-5,1e-5):
                    outputs=[]
                    for sign in (-1,1):
                        shifted_laws=tuple(rho+sign*h*dr for rho,dr in zip(laws,d["laws"]))
                        out=oracle.solve(layer.cells,drive+sign*h*d["drive"],shifted_laws,
                                         gains+sign*h*d["gains"],links+sign*h*d["links"],
                                         floors+sign*h*d["minimum_costs"])
                        outputs.append(float(cot@flatten_result(out)))
                    fd=(outputs[1]-outputs[0])/(2*h)
                    error_grad=abs(analytic-fd)
                    max_gradient=max(max_gradient,error_grad)
                    assert error_grad<=3e-6
                    checks.append({"step":h,"analytic":analytic,"independent_fd":fd,"error":error_grad})
                directions.append({"id":direction_id,"direction":d,"checks":checks})
            rows.append({"drive":drive,"law_id":law_id,"laws":laws,
                         "control":result["control"],"boundary":result["boundary"],
                         "observables":result["observables"],"oracle_primal_error":error,
                         "weighted_control_error_bound":result["weighted_control_error_bound"],
                         "iterations":result["iterations"],"cotangent":cot,
                         "directions":directions,"local_regimes":[v["regime"] for v in result["local"]]})

    # A strict two-layer topology: drive changes only the lower cells.
    strict=np.array([[.03,0.,0.,0.],[0.,-.02,0.,0.],[.1,-.08,.02,0.],[-.06,.12,0.,-.01]])
    cut=strict.copy();cut[2:,:2]=0.
    laws=tuple(np.full(n,1/n) for n in layer.state_sizes)
    full_outputs,cut_outputs,cut_gradients=[],[],[]
    for value in (-2.,0.,2.):
        drive=np.array([value,-.5*value,.4,-.3])
        full=layer.solve(drive,laws,gains,strict)
        removed=layer.solve(drive,laws,gains,cut)
        full_outputs.append(full["boundary"][2:]);cut_outputs.append(removed["boundary"][2:])
        grad=layer.adjoint(removed,boundary_cotangent=np.array([0.,0.,1.,-1.]))
        cut_gradients.append(grad["drive"][:2])
    full_spread=float(np.max(np.ptp(np.asarray(full_outputs),axis=0)))
    cut_spread=float(np.max(np.ptp(np.asarray(cut_outputs),axis=0)))
    cut_gradient=float(np.max(np.abs(cut_gradients)))
    assert full_spread>1e-5 and cut_spread<3e-11 and cut_gradient==0

    # Same-generator C/R remain C1 even for an active atom at the current wall.
    base=layer.cells[0]
    zero_boundary=layer.local(0,0.)["boundary"]
    atom_layer=Layer([replace(base,active_positions=np.array([zero_boundary]))])
    at0=atom_layer.local(0,0.)
    atom_checks=[]
    for h in (1e-3,1e-4,1e-5,1e-6):
        plus=atom_layer.local(0,h)["fields"][0]
        minus=atom_layer.local(0,-h)["fields"][0]
        fd=(plus-minus)/(2*h)
        analytic=at0["field_control_derivatives"][0]
        err=float(np.max(abs(fd-analytic)))
        atom_checks.append({"step":h,"analytic":analytic,"fd":fd,"max_error":err})
    assert atom_checks[-1]["max_error"]<3e-6
    assert atom_checks[-1]["max_error"]<atom_checks[0]["max_error"]/50

    rejection=None
    try:
        layer.domain(gains,np.eye(4)*10)
    except ValueError as error:
        rejection=str(error)
    assert rejection is not None
    source_hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest()
                   for p in (HERE/"layer.py",HERE/"oracle.py",HERE/"qualify.py",HERE/"PROTOCOL.md",HERE/"UPSTREAM_MANIFEST.json")}
    return {"schema":"hcsn.same-step-coupled-qvi.v1","status":"PASS","source_hashes":source_hashes,
            "scope":"Simultaneous boundary/control layer at fixed current physical laws; no moving-wall state transition",
            "summary":{"coupled_cases":len(rows),"direction_step_checks":len(rows)*10*3,
                       "max_primal_error":max_primal,"max_adjoint_direction_error":max_gradient,
                       "unweighted_row_bound":domain["unweighted_row_bound"],
                       "weighted_contraction":domain["contraction"],
                       "spectral_radius_diagnostic":domain["spectral_radius_diagnostic"],
                       "uncut_upper_boundary_spread":full_spread,"cut_upper_boundary_spread":cut_spread,
                       "cut_lower_drive_adjoint":cut_gradient,"elapsed_seconds":time.perf_counter()-started},
            "domain":{k:v for k,v in domain.items() if k not in ("gains","links")},
            "value_control_bounds":layer.value_control_bounds,"boundary_control_bounds":layer.boundary_control_bounds,
            "gains":gains,"links":links,"contracts":rows,
            "boundary_cut":{"uncut":full_outputs,"cut":cut_outputs,"cut_gradients":cut_gradients},
            "active_atom_at_wall":atom_checks,"unresolved_domain_rejection":rejection}


if __name__=="__main__":
    path=HERE/"RESULTS.json"
    if path.exists():raise SystemExit("Refusing to overwrite RESULTS.json")
    result=convert(qualify())
    path.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result["summary"],indent=2))
