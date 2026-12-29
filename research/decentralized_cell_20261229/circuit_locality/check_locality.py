"""Frozen 120-grid qualification, with separate structural/negative controls."""
import os
for name in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[name]="2"
import hashlib,json,platform,sys,time,traceback
from pathlib import Path
import numpy as np
import scipy
from threadpoolctl import threadpool_info
from locality import Network,neighborhood,restrict_zero_boundary,exact_moments,coupling_bound,radius_bound,ndu,TOL

HERE=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def sources():return {n:sha(HERE/n) for n in ["locality.py","check_locality.py","THEORY_ZH.md","PROTOCOL_ZH.md"]}
def graphs():
    n=8; out={}
    a=np.zeros((n,n))
    for i in range(n-1):a[i,i+1]=.2
    out["chain"]=Network(np.full(n,.1),a.copy(),np.full(n,.5))
    a=np.zeros((n,n))
    for i in range(n):a[i,(i+1)%n]=a[i,(i-1)%n]=.15
    out["ring"]=Network(np.full(n,.1),a,np.full(n,.5))
    a=np.zeros((n,n));a[0,1:]=.05
    out["star"]=Network(np.full(n,.1),a,np.full(n,.5))
    a=np.full((n,n),.04);np.fill_diagonal(a,0)
    out["dense"]=Network(np.full(n,.1),a,np.full(n,.5))
    a=np.zeros((n,n))
    for i in range(n-1):a[i,i+1]=.9
    out["strong_chain"]=Network(np.full(n,.05),a,np.full(n,.1))
    return out
def main():
    before=sources()
    (HERE/"PRE_RUN_SOURCES.json").write_text(json.dumps(before,indent=2)+"\n")
    started=time.perf_counter()
    records=[]; extras=[]; failures=[]; cached={}
    for name,net in graphs().items():
        for t in [.1,1.,4.,16.]:
            for eta in [.05,.7]:
                full=exact_moments(net,0,eta,t)
                full_value=ndu(full)
                for r in [0,1,2]:
                    row={"graph":name,"time":t,"eta":eta,"radius":r}
                    try:
                        u=neighborhood(net,0,r); local=restrict_zero_boundary(net,u)
                        ref=exact_moments(local,u.index(0),eta,t); local_value=ndu(ref)
                        bound=coupling_bound(net,u,0,eta,t); e=bound["epsilon"]
                        errors={k:abs(full[k]-ref[k]) for k in ["mean","second","variance","ready"]}
                        value_error=abs(full_value["value"]-local_value["value"])
                        value_bound=(1/1.2)*(1+.4)*e+(1/1.2)*(full_value["residual"]+local_value["residual"])
                        radial=radius_bound(net,0,r,eta,t)
                        checks={
                            "ready":errors["ready"]<=bound["phase_bound"]+TOL,
                            "mean":errors["mean"]<=e+TOL,
                            "second":errors["second"]<=2*e+TOL,
                            "variance":errors["variance"]<=4*e+TOL,
                            "ndu":value_error<=value_bound+TOL,
                            "radius_mean":errors["mean"]<=radial+TOL,
                            "matrix_no_worse_than_radial":e<=radial+TOL}
                        row.update(local_indices=u,full=full,local=ref,bound=bound,radial_bound=radial,
                                   errors=errors,ndu_error=value_error,ndu_bound=value_bound,
                                   full_ndu=full_value,local_ndu=local_value,checks=checks,passed=all(checks.values()))
                        if not row["passed"]:failures.append({"row":len(records),"checks":checks})
                    except Exception as exc:
                        row.update(passed=False,error=repr(exc),traceback=traceback.format_exc())
                        failures.append({"row":len(records),"error":repr(exc)})
                    records.append(row)
    net=graphs()["chain"]; full=exact_moments(net,0,.7,1)
    local=exact_moments(restrict_zero_boundary(net,[0]),0,.7,1)
    actual=abs(full["mean"]-local["mean"])
    extras.append({"name":"omitted_boundary_zero_bound_is_rejected","actual_mean_error":actual,
                   "wrong_bound":0.,"passed":actual>TOL})
    net=Network(np.full(8,.1),np.zeros((8,8)),np.full(8,.5))
    full=exact_moments(net,0,.7,4); local=exact_moments(restrict_zero_boundary(net,[0]),0,.7,4)
    b=coupling_bound(net,[0],0,.7,4)
    extras.append({"name":"independent_zero_boundary","bound":b["epsilon"],
                   "mean_error":abs(full["mean"]-local["mean"]),
                   "passed":b["epsilon"]==0 and abs(full["mean"]-local["mean"])<=TOL})
    covered=[r for r in records if len(r.get("local_indices",[]))==8]
    extras.append({"name":"complete_local_cover","case_count":len(covered),
                   "passed":bool(covered) and all(r["bound"]["epsilon"]==0 and max(r["errors"].values())<=TOL for r in covered)})
    def rejects(fn):
        try:fn()
        except (ValueError,FloatingPointError,OverflowError):return True
        return False
    net=graphs()["chain"]
    invalid=[]
    for eta,t in [(float("nan"),1.),(float("inf"),1.),(.7,float("nan")),(.7,float("inf"))]:
        for method in ["comparison","radius","reference"]:
            fn=(lambda:coupling_bound(net,[0],0,eta,t)) if method=="comparison" else (
                (lambda:radius_bound(net,0,0,eta,t)) if method=="radius" else (lambda:exact_moments(net,0,eta,t)))
            invalid.append({"method":method,"eta":str(eta),"time":str(t),"rejected":rejects(fn)})
    extras.append({"name":"nonfinite_eta_time_rejected","cases":invalid,"passed":all(x["rejected"] for x in invalid)})
    huge=Network(np.array([.1,.1]),np.array([[0.,.2],[0.,0.]]),np.full(2,1e308))
    extras.append({"name":"finite_input_comparison_overflow_rejected",
                   "passed":rejects(lambda:coupling_bound(huge,[0],0,.7,4.))})
    extras.append({"name":"finite_input_reference_overflow_rejected",
                   "passed":rejects(lambda:exact_moments(huge,0,.7,4.))})
    large=Network(np.array([.1,.1]),np.array([[0.,.2],[0.,0.]]),np.full(2,1e100))
    finite=coupling_bound(large,[0],0,.7,1e-100)
    extras.append({"name":"large_representable_finite_case_retained","epsilon":finite["epsilon"],
                   "passed":0<finite["epsilon"]<1 and all(np.isfinite(finite[k]).all() for k in ["d","integrated_d"])})
    extras.append({"name":"duplicate_local_indices_rejected",
                   "passed":rejects(lambda:coupling_bound(net,[0,0],0,.7,1.))})
    extras.append({"name":"sources_unchanged","passed":sources()==before})
    for x in extras:
        if not x["passed"]:failures.append({"extra":x["name"]})
    result={"schema":"hepta.circuit-locality.qualification.v1","completed":True,
            "grid_count":len(records),"grid_passed":sum(x["passed"] for x in records),
            "additional_checks":extras,"failures":failures,"sources":before,
            "python":sys.version,"platform":platform.platform(),"numpy":np.__version__,"scipy":scipy.__version__,
            "threadpools":threadpool_info(),"science_seconds":time.perf_counter()-started,
            "absolute_numeric_tolerance":TOL,"records":records,
            "interpretation":"Finite deterministic numerical qualification; no independent user samples, training, or certified floating-point error."}
    (HERE/"RESULTS.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    summary={k:result[k] for k in ["completed","grid_count","grid_passed","additional_checks","failures","science_seconds"]}
    print(json.dumps(summary))
    return bool(failures)
if __name__=="__main__":raise SystemExit(main())
