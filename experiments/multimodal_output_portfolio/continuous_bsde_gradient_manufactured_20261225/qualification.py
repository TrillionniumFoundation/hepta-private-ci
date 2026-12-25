"""Fixed comparisons. Raw returned products precede every numerical assertion."""
from config import *
from grid_forward import forward
from grid_adjoint import reverse
from fourier_reference import reference
from qualification_refusals import refusal_cases
def err(a,b):return abs(a-b)/max(1.0,abs(a),abs(b))
def require(condition,message):
    if not condition:raise AssertionError(message)
def run(store,ledger):
    continuous={}
    for kind in KINDS:
        continuous[kind]=reference(THETA,C0,kind,None,ledger,store,"references/continuous_"+kind)
    traces={};grid_rows=[];pair_rows=[]
    for m in GRIDS:
        for kind in KINDS:
            label="grids/M%d/%s"%(m,kind)
            tr=forward(THETA,C0,m,kind,ledger,store,label+"/forward",True)
            traces[(m,kind)]=tr
            rev=reverse(tr,tr.owner,ledger,store,label+"/adjoint")
            ref=reference(THETA,C0,kind,m,ledger,store,label+"/finite_reference")
            exact=continuous[kind]
            row={"grid":m,"kind":kind,"numeric":tr.result,"adjoint":rev,
                 "finite_reference":ref,"continuous_reference":exact,
                 "value_errors":{k:{"finite":err(tr.result[k],ref[k]),
                   "continuous":abs(tr.result[k]-exact[k])} for k in ("moment","utility")}}
            local=[]
            for k,name in enumerate(NAMES):
                r={"grid":m,"kind":kind,"parameter":name,"coordinate":k}
                for field in ("moment_gradient","utility_gradient"):
                    r[field]={"tangent":tr.result[field][k],"adjoint":rev[field][k],
                        "finite":ref[field][k],"continuous":exact[field][k],
                        "tangent_adjoint_error":err(tr.result[field][k],rev[field][k]),
                        "tangent_finite_error":err(tr.result[field][k],ref[field][k]),
                        "continuous_abs_error":abs(tr.result[field][k]-exact[field][k])}
                local.append(r)
            store.json(label+"/COMPARISONS.json",{"values":row,"derivatives":local})
            grid_rows.append(row);pair_rows.extend(local)
            for v in row["value_errors"].values():
                require(v["finite"]<=TOL_DISCRETE,"finite eigenvalue mismatch")
                require(v["continuous"]<=VALUE_CONTINUOUS_FACTOR/(m*m),"continuous value threshold")
            require(abs(ref["imaginary_residual"])<=TOL_DISCRETE,"conjugate symmetry")
            for r in local:
                for field in ("moment_gradient","utility_gradient"):
                    v=r[field]
                    require(v["tangent_adjoint_error"]<=TOL_ADJOINT,"transpose mismatch")
                    require(v["tangent_finite_error"]<=TOL_DISCRETE,"finite derivative mismatch")
                    require(v["continuous_abs_error"]<=GRAD_CONTINUOUS_FACTOR/(m*m),
                            "continuous derivative threshold")
    fd=[]
    for coordinate,name in enumerate(NAMES):
        for step_index,step in enumerate(FD_STEPS):
            sides={}
            for sign,word in ((-1,"minus"),(1,"plus")):
                theta=list(THETA);theta[coordinate]+=sign*step
                for kind in KINDS:
                    label="fd/d%d/h%d/%s/%s"%(coordinate,step_index,word,kind)
                    sides[(sign,kind)]=forward(theta,C0,FD_GRID,kind,ledger,store,label,False).result
            for kind in KINDS:
                good=traces[(FD_GRID,kind)].result["utility_gradient"][coordinate]
                central=(sides[(1,kind)]["utility"]-sides[(-1,kind)]["utility"])/(2*step)
                row={"kind":kind,"coordinate":coordinate,"parameter":name,"step_index":step_index,
                     "step":step,"minus":sides[(-1,kind)],"plus":sides[(1,kind)],
                     "central":central,"good":good,"good_error":err(good,central)}
                store.json("fd/d%d/h%d/%s/PAIR.json"%(coordinate,step_index,kind),row);fd.append(row)
                require(row["good_error"]<=TOL_FD,"finite difference mismatch")
    omissions=[]
    for omission in OMISSIONS:
        for kind in KINDS:
            tr=traces[(FD_GRID,kind)];label="omissions/%s/%s"%(omission,kind)
            bad=reverse(tr,tr.owner,ledger,store,label,omission);witnesses=[]
            for f in fd:
                if f["kind"]!=kind:continue
                value=bad["utility_gradient"][f["coordinate"]]
                gap=err(value,f["central"]);threshold=max(10*f["good_error"],NEGATIVE_FLOOR)
                witnesses.append({**f,"bad":value,"bad_error":gap,
                   "required_bad_error_above":threshold,"exposes_omission":gap>threshold})
            row={"omission":omission,"kind":kind,"bad":bad,"witnesses":witnesses}
            store.json(label+"/FD_WITNESSES.json",row);omissions.append(row)
            designated=NAMES.index(omission)
            require(any(w["exposes_omission"] and w["coordinate"]==designated for w in witnesses),
                    "missing-chain fixture not exposed by FD")
    third=reference(THETA,C0,"external",None,ledger,store,
                    "references/third_moment_credit",terminal_power=3)
    first,second=continuous["ndu"],continuous["external"]
    undo_running=ledger.math("exp",BETA*first["reward"]*T)
    witness={"observable":"phi(X_T), bounded between .69 and 1.31",
      "ndu_credit_expectation":undo_running*second["moment"]/first["moment"],
      "external_credit_expectation":undo_running*third["moment"]/second["moment"],
      "ndu_value":first["utility"],"external_ce":second["utility"],
      "first":first,"second":second,"third":third,
      "scope":"rho=kappa=0, both normalized, different fixed risk amplitudes"}
    witness["expectation_gap"]=witness["external_credit_expectation"]-witness["ndu_credit_expectation"]
    store.json("CREDIT_WITNESS.json",witness)
    require(witness["expectation_gap"]>1e-8,"credit distinction threshold")
    require(first["utility"]-second["utility"]>1e-8,"risk amplitude value ordering")
    refusals=refusal_cases(store,ledger,traces[(FD_GRID,"ndu")]);work=ledger.snapshot()
    counts={"grids":8,"finite_gradient_coordinates_per_quantity":48,
        "fd_scalar_comparisons":len(fd),"omission_pairs":len(omissions),
        "omission_fd_witnesses":sum(len(x["witnesses"]) for x in omissions),"refusals":len(refusals)}
    result={"status":"comparisons_passed_pending_work_gate","grid_results":grid_rows,
      "gradient_comparisons":pair_rows,"finite_differences":fd,"omissions":omissions,
      "credit_witness":witness,"refusals":refusals,"matrix_counts":counts,"work":work,
      "external_moment_gate":{"threshold":1.0,"actual_continuous_reference":second["moment"],
        "feasible":second["moment"]<=1.0,"optimization_performed":False},
      "scope":"bounded periodic manufactured example, not Hepta generation quality"}
    store.json("RESULT_BEFORE_FINAL_ASSERTIONS.json",result)
    require(counts=={"grids":8,"finite_gradient_coordinates_per_quantity":48,
       "fd_scalar_comparisons":24,"omission_pairs":12,"omission_fd_witnesses":144,"refusals":18},
       "matrix count")
    for key,value in EXPECTED.items():
        require(work["counts"][key]==value,"entered count: "+key)
        require(work["completed"][key]==value,"completed count: "+key)
    require(work["counts"]["math_calls"]==work["completed"]["math_calls"],"incomplete special math")
    result["status"]="passed"
    return result
