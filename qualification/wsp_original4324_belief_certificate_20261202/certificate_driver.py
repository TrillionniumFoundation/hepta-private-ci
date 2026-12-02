"""One separate certificate-only dual LP and exact box-completed Farkas verification."""
from pathlib import Path
import json
import os
import resource
import sys
import time
import traceback
import warnings

CPU0=time.process_time()
CHILD0=resource.getrusage(resource.RUSAGE_CHILDREN)
WALL0=time.monotonic()

import numpy as np
from scipy.optimize import linprog
from scipy.sparse import csr_matrix,vstack
import certificate_math as cm
import execution_io as runio
import inputs as inp


def save(path,**arrays):
    with path.open("xb") as handle:
        np.savez_compressed(handle,**arrays);handle.flush();os.fsync(handle.fileno())


def main():
    root=Path(sys.argv[1]).resolve()
    out=root/"execution_v1";out.mkdir(mode=0o700,exist_ok=False);os.umask(0o077)
    protocol=inp.loads((root/"PROTOCOL.json").read_bytes());design=protocol["design"]
    budget=runio.Budget(CPU0,CHILD0,WALL0,180,360)
    captured={};records={};original_protocol=None
    status="CERTIFICATE_STUDY_INCOMPLETE";phase="source_and_input_admission";error=None
    solver_calls=0;solver_report=None;proof=None;construction=None
    try:
        seal=inp.loads((root/"SOURCE_SEAL.json").read_bytes())
        assert seal["schema"]=="hepta.b49.exact-certificate.source-seal.v1"
        source=out/"source";source.mkdir(mode=0o700)
        for name,item in seal["files"].items():
            assert Path(name).name==name
            raw=inp.pin(root/name,item["sha256"],item["bytes"])
            inp.write_bytes(source/name,raw);captured[name]=item
        raw=(root/"SOURCE_SEAL.json").read_bytes()
        inp.write_bytes(source/"SOURCE_SEAL.json",raw)
        captured["SOURCE_SEAL.json"]={"bytes":len(raw),"sha256":inp.sha(raw)}
        for item in protocol["inputs"].values():
            inp.pin(item["path"],item["sha256"],item["bytes"])
            records[item["path"]]=item
        original_protocol=inp.loads(Path(protocol["inputs"]["original_protocol"]["path"]).read_bytes())
        runio.runtime_check(original_protocol)
        inp.write_json(out/"INTENT.json",{"source_commit":seal["git_commit"],"original_solver_calls":1,
            "additional_certificate_solver_calls_maximum":1,"original_proposal_not_retried":True,
            "model_calls":0,"native_calls":0,"owner_calls":0,"new_worlds":0})
        phase="construct_one_certificate_dual"
        with np.load(protocol["inputs"]["supplied_matrix"]["path"],allow_pickle=False) as z:
            lp={k:z[k].copy() for k in z.files}
        enclosure=inp.loads(Path(protocol["inputs"]["threshold_enclosures"]["path"]).read_bytes())
        n=design["action_rows"];assert n==72405
        assert len(lp["rhs"])==n+98 and len(lp["lower"])==98
        assert np.all(lp["lower"][:49]==-8) and np.all(lp["upper"][:49]==8)
        assert np.all(lp["lower"][49:]==0) and np.all(np.isposinf(lp["upper"][49:]))
        assert np.array_equal(lp["objective"],np.r_[np.zeros(49),np.ones(49)])
        assert np.all(lp["row_kind"][:n]<2) and np.all(lp["row_kind"][n:]==2)
        end=int(lp["pointers"][n])
        actions=csr_matrix((lp["coefficients"][:end],lp["columns"][:end],lp["pointers"][:n+1]),shape=(n,49),copy=False)
        boxes=csr_matrix((np.tile([1.,-1.],49),np.repeat(np.arange(49,dtype="<i4"),2),np.arange(99,dtype="<i4")),shape=(98,49))
        primal=vstack([actions,boxes],format="csr")
        equality=vstack([primal.T,csr_matrix(np.ones((1,n+98),dtype="<f8"))],format="csc")
        objective=np.r_[lp["rhs"][:n],np.full(98,8.)]
        eq_rhs=np.r_[np.zeros(49),1.]
        outer=np.asarray(cm.outer_rhs(lp,enclosure,n),dtype="<f8")
        save(out/"RELAXED_OUTER_RHS.private.npz",rhs=outer)
        save(out/"DUAL_SUPPLIED.private.npz",data=equality.data,indices=equality.indices,
            indptr=equality.indptr,objective=objective,equality_rhs=eq_rhs,
            lower=np.zeros(n+98),upper=np.full(n+98,np.inf))
        construction={"dual_variables":n+98,"dual_equalities":50,"stored_coefficients":int(equality.nnz),
            "action_rows":n,"box_rows":98,"epigraph_variables_eliminated_exactly":49,
            "original_matrix_sha256":protocol["inputs"]["supplied_matrix"]["sha256"],"new_model_calls":0}
        inp.write_json(out/"CONSTRUCTION.json",construction)
        budget.check()
        inp.write_json(out/"SOLVER_REQUESTED.json",{"ordinal_in_this_scope":1,"original_solver_calls":1,
            "method":design["solver"]["method"],"options":design["solver"]["options"],
            "input_sha256":runio.file_hash(out/"DUAL_SUPPLIED.private.npz"),
            "cpu_before":budget.cpu(),"wall_before":budget.wall(),"completion_claimed":False})
        phase="one_additional_certificate_linprog"
        solver_calls=1;before_cpu,before_wall=budget.cpu(),budget.wall()
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            answer=linprog(objective,A_eq=equality,b_eq=eq_rhs,bounds=(0,None),
                method=design["solver"]["method"],options=design["solver"]["options"])
        solver_report={"status":int(answer.status),"success":bool(answer.success),"message":str(answer.message),
            "nit":int(answer.nit),"objective":None if answer.fun is None else float(answer.fun),
            "cpu_seconds":budget.cpu()-before_cpu,"wall_seconds":budget.wall()-before_wall,
            "warnings":[str(w.message) for w in caught],"numerical_status_is_not_a_certificate":True}
        returned={}
        for name in ("x","slack","con"):
            value=getattr(answer,name,None)
            if value is not None:returned[name]=np.asarray(value,dtype="<f8")
        for group in ("eqlin","ineqlin","lower","upper"):
            values=getattr(answer,group,None)
            if values is not None:
                for key in ("residual","marginals"):
                    if values.get(key) is not None:returned[group+"_"+key]=np.asarray(values[key],dtype="<f8")
        save(out/"SOLVER_RETURNED.private.npz",**returned)
        inp.write_json(out/"SOLVER_RESULT.json",solver_report)
        budget.check()
        if answer.x is None:
            status="CERTIFICATE_NUMERICAL_NO_ENDPOINT_UNPROVEN"
        elif np.shape(answer.x)!=(n+98,) or not np.isfinite(answer.x).all():
            status="CERTIFICATE_ENDPOINT_NONFINITE_OR_WRONG_SHAPE"
        else:
            phase="exact_box_completion_and_independent_serialized_verification"
            certificate=cm.construct(lp,answer.x[:n],outer,budget.check)
            certificate["original_matrix_sha256"]=protocol["inputs"]["supplied_matrix"]["sha256"]
            certificate["outer_rhs_sha256"]=runio.file_hash(out/"RELAXED_OUTER_RHS.private.npz")
            inp.write_json(out/"CERTIFICATE_ATTEMPT.private.json",certificate)
            # Reload immutable source coefficients and the serialized proof before verifying.
            inp.pin(protocol["inputs"]["supplied_matrix"]["path"],protocol["inputs"]["supplied_matrix"]["sha256"])
            with np.load(protocol["inputs"]["supplied_matrix"]["path"],allow_pickle=False) as z:
                reloaded={k:z[k].copy() for k in z.files}
            with np.load(out/"RELAXED_OUTER_RHS.private.npz",allow_pickle=False) as z:
                reloaded_outer=z["rhs"].copy()
            assert reloaded_outer.tobytes()==np.asarray(cm.outer_rhs(reloaded,enclosure,n),dtype="<f8").tobytes()
            proof=cm.verify(reloaded,reloaded_outer,inp.loads((out/"CERTIFICATE_ATTEMPT.private.json").read_bytes()),budget.check)
            inp.write_json(out/"EXACT_VERIFICATION.json",proof)
            status=("EXACT_FARKAS_INNER_AND_RELAXED_MATHEMATICAL_OUTER" if proof["relaxed_mathematical_outer_exact_farkas"]
                else "EXACT_FARKAS_CONTRACTED_INNER_ONLY" if proof["inner_exact_farkas"] else "NO_EXACT_CONTRADICTION_FROM_ONE_RETURNED_VECTOR")
        budget.check()
    except BaseException as exception:
        status="CERTIFICATE_STUDY_FAILED_OR_INCOMPLETE";error=repr(exception)
        inp.write_json(out/"ERROR.json",{"phase":phase,"error":error,"traceback":traceback.format_exc()})
    finally:
        source_changes=runio.source_changes(root,out,captured)
        runtime_changes=[] if original_protocol is None else runio.runtime_changes(original_protocol)
        input_changes=runio.input_changes(records)
        resources={"cpu_seconds":budget.cpu(),"wall_seconds":budget.wall()}
        resources["passed"]=resources["cpu_seconds"]<=180 and resources["wall_seconds"]<=360
        if source_changes or runtime_changes or input_changes:status="CERTIFICATE_SOURCE_RUNTIME_OR_INPUT_CHANGED"
        if not resources["passed"]:status="CERTIFICATE_RESOURCE_BUDGET_FAILED"
        result={"schema":"hepta.b49.exact-certificate.result.v1","status":status,"phase":phase,"error":error,
            "original_scientific_result_unchanged":"NUMERICAL_NO_ENDPOINT_UNPROVEN",
            "original_solver_calls":1,"additional_solver_calls":solver_calls,"construction":construction,
            "solver":solver_report,"exact_verification":proof,"model_calls":0,"native_calls":0,"owner_calls":0,
            "new_worlds":0,"source_changes":source_changes,"runtime_changes":runtime_changes,"input_changes":input_changes,
            "resource_gate":resources,"source_seal_sha256":runio.file_hash(root/"SOURCE_SEAL.json"),
            "native_libm_impossibility_certified":False,"production_adoption":False,"NDU":"Unpriced"}
        inp.write_json(out/"RESULT.json",result);runio.final_manifest(out)
        print(json.dumps(result))
    return 0 if error is None and resources["passed"] and not source_changes and not runtime_changes and not input_changes else 1


if __name__=="__main__":
    sys.exit(main())
