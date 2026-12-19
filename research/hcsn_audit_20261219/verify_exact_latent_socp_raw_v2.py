"""Independent saved-array review; never imports the editor or calls a solver."""

import argparse
import hashlib
import json
from pathlib import Path
import time

import numpy as np
from scipy import sparse
from scipy.special import erfc, expit, logsumexp

CHECKS = []


def check(name, passed, detail=None):
    CHECKS.append({"name": name, "passed": bool(passed), "detail": detail})


def maxabs(value):
    return float(np.max(np.abs(value))) if np.size(value) else 0.0


def near(name, actual, expected, atol=2e-8, rtol=2e-8):
    actual, expected = np.asarray(actual), np.asarray(expected)
    valid = actual.shape == expected.shape and np.allclose(actual, expected, atol=atol, rtol=rtol, equal_nan=False)
    error = maxabs(actual - expected) if actual.shape == expected.shape else None
    check(name, valid, {"maximum_absolute_error": error})


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_shard(path):
    with np.load(path, allow_pickle=False) as saved:
        record = json.loads(str(saved["record_json"].item()))
        arrays = {key: saved[key].copy() for key in saved.files if key != "record_json"}
    return record, arrays


def chart(z, kind, protocol):
    p = expit(z)
    if np.any(p <= 0) or np.any(p >= 1):
        raise ValueError("noninterior chart")
    m, n = z.shape
    jac = np.zeros((n, m, m))
    if kind == "linear_qualification":
        jac[:] = np.eye(m)
        return p, p.copy(), z.copy(), jac
    lower = np.asarray(protocol["physical_box"]["lower"])
    widths = np.asarray(protocol["physical_box"]["upper"]) - lower
    physical = lower[None, :, None] + widths[None, :, None] * p.reshape(m // 4, 4, n)
    raw = np.empty_like(z)
    T, reset = protocol["physics"]["horizon"], protocol["physics"]["reset_margin"]
    for block in range(m // 4):
        for sample in range(n):
            x, sigma, refractory, kappa = physical[block, :, sample]
            duration = T - refractory
            w, v = x / (sigma * np.sqrt(T)), (x + reset) / (sigma * np.sqrt(duration))
            pw, pv = np.exp(-w*w/2)/np.sqrt(2*np.pi), np.exp(-v*v/2)/np.sqrt(2*np.pi)
            h_w, h_v = erfc(w/np.sqrt(2)), erfc(v/np.sqrt(2))
            raw[4*block:4*block+4, sample] = (
                kappa*x*x, (1-w*w)*h_w+2*w*pw,
                h_w+h_v, w*pw/T+v*pv/duration)
            derivative = np.zeros((4,4))
            derivative[0] = (2*kappa*x, 0, 0, x*x)
            derivative[1,0] = -2*w*h_w/(sigma*np.sqrt(T))
            derivative[1,1] = 2*w*w*h_w/sigma
            derivative[2,0] = -2*pw/(sigma*np.sqrt(T))-2*pv/(sigma*np.sqrt(duration))
            derivative[2,1] = 2*(w*pw+v*pv)/sigma
            derivative[2,2] = -v*pv/duration
            derivative[3,0] = pw*(1-w*w)/(T*sigma*np.sqrt(T))+pv*(1-v*v)/(duration*sigma*np.sqrt(duration))
            derivative[3,1] = -(w*pw*(1-w*w)/T+v*pv*(1-v*v)/duration)/sigma
            derivative[3,2] = v*pv*(3-v*v)/(2*duration*duration)
            idx = slice(4*block,4*block+4)
            jac[sample, idx, idx] = derivative @ np.diag(widths*p[idx,sample]*(1-p[idx,sample]))
    return p, physical, raw, jac


def output(raw, B, bias, labels):
    logits = B @ raw + bias[:,None]
    normalizer = logsumexp(logits, axis=0)
    probability = np.exp(logits-normalizer)
    ce = normalizer-logits[labels,np.arange(labels.size)]
    pairs = [(i,j) for i,y in enumerate(labels) for j in range(B.shape[0]) if j != y]
    margin = np.asarray([logits[labels[i],i]-logits[j,i] for i,j in pairs])
    return logits, probability, ce, margin, pairs


def cone_error(vector, cones, dual=False):
    error, offset = 0.0, 0
    for item in cones:
        block = vector[offset:offset+item["dimension"]]
        offset += item["dimension"]
        if item["kind"] == "zero":
            violation = 0.0 if dual else maxabs(block)
        elif item["kind"] == "nonnegative":
            violation = max(0.0, -float(np.min(block)))
        elif item["kind"] == "soc":
            violation = max(0.0, float(np.sqrt(np.sum(block[1:]**2))-block[0]))
        else:
            raise ValueError("unknown saved cone")
        error = max(error, violation)
    if offset != vector.size:
        raise ValueError("cone size mismatch")
    return error


def review_shard_manifest(directory, summary):
    listed = []
    for entry in summary["shards"]:
        path = directory / entry["file"]
        check(str(path)+":sha256", file_hash(path) == entry["sha256"])
        check(str(path)+":bytes", path.stat().st_size == entry["bytes"])
        record, arrays = read_shard(path)
        check(str(path)+":array_keys", sorted(arrays) == entry["array_keys"])
        check(str(path)+":record_status", record.get("status") == entry["record_status"])
        listed.append(entry["file"])
    check(str(directory)+":complete_shard_inventory", sorted(listed) == sorted(path.name for path in directory.glob("*.npz")))


def review_case(spec, directory, protocol):
    prefix = spec["id"]
    summary = json.loads((directory/"summary.json").read_text())
    review_shard_manifest(directory, summary)
    input_record, data = read_shard(directory/"input.npz")
    for key in ("rho", "gamma_floor"):
        check(prefix+":"+key, input_record[key] == spec.get(key,0.0))
    A, Aref, X, Q, L, B, bias, labels = (data[key] for key in
        ("A","reference","X","Q","L","B","bias","labels"))
    m, d, n = A.shape[0], A.shape[1], X.shape[1]
    rho, floor = float(spec["rho"]), float(spec.get("gamma_floor",0.0))
    if spec.get("fixture") == "basis_4_in_5":
        center_raw = chart(np.zeros((4,1)),spec["chart"],protocol)[2][:,0]
        fixture = {"A":np.zeros((4,5)),"reference":np.zeros((4,5)),
                   "X":np.eye(5)[:,:4],"Q":np.eye(5)[:,4:],"L":np.eye(5),
                   "B":20*np.eye(4),"bias":-20*center_raw,"labels":np.arange(4)}
    else:
        fixture = {key:np.asarray(spec[key]) for key in
                   ("A","reference","X","Q","L","B","bias","labels")}
    for key,value in fixture.items():
        near(prefix+":input:"+key,data[key],value,atol=2e-12,rtol=2e-12)
    check(prefix+":expected_case_status",summary["status"] == spec["expected"]["status"])
    if summary["status"] == "input_rejected":
        reason = summary["reason"]
        if reason == "current_outside_budget":
            check(prefix+":actual_outside_budget",np.linalg.norm((A-Aref)@L)>rho+1e-8)
        elif reason == "nonorthonormal_Q":
            check(prefix+":actual_nonorthonormal_Q",maxabs(Q.T@Q-np.eye(Q.shape[1]))>1e-8)
        else:
            check(prefix+":known_input_rejection",False,reason)
        check(prefix+":no_solver_arrays",not (directory/"solver.npz").exists())
        return {"case_id":prefix,"status":summary["status"],"solver_calls":0}
    _, geo = read_shard(directory/"geometry.npz")
    p, physical, raw, J = chart(A@X,spec["chart"],protocol)
    logits, pi, ce, margin, pairs = output(raw,B,bias,labels)
    for key,value in (("initial_latent",A@X),("initial_normalized_physical_probability",p),
                      ("initial_physical",physical),("initial_raw",raw),("initial_logits",logits),
                      ("initial_class_probability",pi),("initial_ce",ce),("initial_margin",margin),
                      ("initial_pairs",np.asarray(pairs)),("jacobians",J)):
        near(prefix+":"+key,geo[key],value)
    S = X-Q@(Q.T@X)
    K = np.linalg.pinv(S,rcond=protocol["geometry"]["relative_rank_threshold"])
    N = geo["null"]
    near(prefix+":S",geo["S"],S)
    near(prefix+":K",geo["K"],K)
    near(prefix+":null_orthonormal",N.T@N,np.eye(N.shape[1]))
    near(prefix+":nullspace",S@N,np.zeros((d,N.shape[1])))
    near(prefix+":row_projector",K@S,np.eye(n)-N@N.T)
    lower,upper=np.log((1-p)/(2-p)),np.log((1+p)/p)
    near(prefix+":exact_box_lower",geo["lower"],lower)
    near(prefix+":exact_box_upper",geo["upper"],upper)
    problem_record, problem = read_shard(directory/"problem.npz")
    C = sparse.csc_matrix((problem["cone_matrix_data"],problem["cone_matrix_indices"],
                           problem["cone_matrix_indptr"]),
                          shape=tuple(problem["cone_matrix_shape"])).toarray()
    b,q = problem["cone_b"],problem["cone_q"]
    variables=m*n+1
    equality_rows=m*N.shape[1]
    inequality_rows=len(pairs)+2*m*n+1
    soc_rows=1+m*L.shape[1]
    expected_C=np.zeros((equality_rows+inequality_rows+soc_rows,variables))
    expected_b=np.zeros(expected_C.shape[0])
    index=0
    for null_column in range(N.shape[1]):
        for output_coordinate in range(m):
            for sample in range(n):
                expected_C[index,sample*m+output_coordinate]=N[sample,null_column]
            index+=1
    gradients=[]
    for sample,other in pairs:
        gradient=(B[labels[sample]]-B[other])@J[sample]
        gradients.append(gradient)
        expected_C[index,sample*m:(sample+1)*m]=-gradient
        expected_C[index,-1]=1
        index+=1
    for coordinate in range(m*n):
        expected_C[index,coordinate]=1
        expected_b[index]=upper.ravel(order="F")[coordinate]
        index+=1
    for coordinate in range(m*n):
        expected_C[index,coordinate]=-1
        expected_b[index]=-lower.ravel(order="F")[coordinate]
        index+=1
    expected_C[index,-1]=-1
    expected_b[index]=-floor
    index+=1
    expected_b[index]=rho
    index+=1
    expected_b[index:]=((A-Aref)@L).ravel(order="F")
    for coordinate in range(m*n):
        unit=np.zeros((m,n))
        unit[coordinate % m,coordinate//m]=1
        expected_C[index:,coordinate]=-(unit@K@L).ravel(order="F")
    near(prefix+":canonical_cone_matrix",C,expected_C)
    near(prefix+":canonical_cone_b",b,expected_b)
    near(prefix+":canonical_cone_q",q,np.concatenate((np.zeros(m*n),[-1.])))
    near(prefix+":independent_margin_gradients",problem["margin_directional_rows"],np.asarray(gradients))
    cones=[]
    if equality_rows: cones.append({"kind":"zero","dimension":equality_rows})
    cones += [{"kind":"nonnegative","dimension":inequality_rows},{"kind":"soc","dimension":soc_rows}]
    check(prefix+":cone_layout",problem_record["cones"]==cones)
    solver_record,sol = read_shard(directory/"solver.npz")
    z=sol["solver_z"]
    tol=protocol["checks"]["solver_relative_tolerance"]
    check(prefix+":finite_dual",np.isfinite(z).all())
    solver_calls=summary["ledger_before_final_manifest"]["counts"].get("solver_calls",0)
    check(prefix+":one_retained_solver_call",solver_calls==1)
    if solver_record["status"] == "PrimalInfeasible":
        separation=-float(b@z)
        check(prefix+":strict_dual_separation",separation>0)
        witness=z/separation
        scale=max(1.,float(np.linalg.norm(witness)))
        check(prefix+":dual_nullspace",maxabs(C.T@witness)<=tol*max(1.,maxabs(C)*scale))
        check(prefix+":dual_cone",cone_error(witness,cones,dual=True)<=tol*scale)
        near(prefix+":normalized_separation",b@witness,-1.,atol=tol,rtol=0)
        near(prefix+":saved_separation_vector",sol["dual_separation_vector"],witness)
        check(prefix+":no_infeasible_candidates",not list(directory.glob("candidate_*.npz")))
        return {"case_id":prefix,"status":summary["status"],"solver_status":solver_record["status"],
                "solver_calls":solver_calls,"dual_separation":separation}
    if solver_record["status"] != "Solved":
        check(prefix+":unsupported_status_not_accepted",summary["status"]!="accepted")
        return {"case_id":prefix,"status":summary["status"],"solver_status":solver_record["status"],
                "solver_calls":solver_calls}
    x,s=sol["solver_x"],sol["solver_s"]
    slack=b-C@x
    primal_scale=max(1.,maxabs(b),maxabs(C@x),maxabs(s))
    dual_scale=max(1.,maxabs(q),maxabs(C.T@z))
    slack_scale=max(1.,np.linalg.norm(slack),np.linalg.norm(s))
    check(prefix+":primal_equation",maxabs(C@x+s-b)<=tol*primal_scale)
    check(prefix+":computed_primal_cone",cone_error(slack,cones)<=tol*slack_scale)
    check(prefix+":returned_primal_cone",cone_error(s,cones)<=tol*slack_scale)
    check(prefix+":dual_stationarity",maxabs(C.T@z+q)<=tol*dual_scale)
    check(prefix+":dual_cone",cone_error(z,cones,True)<=tol*max(1.,np.linalg.norm(z)))
    check(prefix+":objective_gap",abs(float(q@x+b@z))<=tol*max(1.,abs(float(q@x)),abs(float(b@z))))
    check(prefix+":complementarity",abs(float(s@z))<=tol*max(1.,np.linalg.norm(s)*np.linalg.norm(z)))
    R=x[:-1].reshape(m,n,order="F")
    gamma=float(x[-1])
    delta_A=R@K
    delta_z=delta_A@X
    gains=np.asarray([gradient@delta_z[:,sample] for gradient,(sample,_) in zip(gradients,pairs)])
    per_sample=np.asarray([min(gain for gain,(which,_) in zip(gains,pairs) if which==sample) for sample in range(n)])
    descent=float(np.mean((1-pi[labels,np.arange(n)])*per_sample))
    def limit(*arrays):
        return protocol["checks"]["absolute_tolerance"]+protocol["checks"]["relative_tolerance"]*max(
            [1.]+[maxabs(array) for array in arrays])
    near(prefix+":rowspace",R@K@S,R)
    near(prefix+":latent_realization",delta_z,R)
    near(prefix+":protected",delta_A@Q,np.zeros((m,Q.shape[1])))
    check(prefix+":endpoint_budget",np.linalg.norm((A-Aref+delta_A)@L)<=rho+limit(R,delta_z,gamma,rho))
    check(prefix+":exact_box",np.all(R>=lower-limit(R,delta_z,gamma,rho)) and np.all(R<=upper+limit(R,delta_z,gamma,rho)))
    check(prefix+":positive_actual_direction",np.min(gains)>protocol["checks"]["positive_direction_floor"])
    check(prefix+":common_margin",np.min(gains)>=gamma-limit(R,delta_z,gamma,rho))
    if "solver_R" in spec["expected"]:
        near(prefix+":analytical_R",R,spec["expected"]["solver_R"],atol=1e-6,rtol=0)
        near(prefix+":analytical_gamma",gamma,spec["expected"]["solver_gamma"],atol=1e-6,rtol=0)
    direction_record,direction = read_shard(directory/"direction.npz")
    for key,value in (("requested_latent_increment",R),("delta_A",delta_A),
                      ("actual_latent_increment",delta_z),("actual_linear_margin_gain",gains),
                      ("minimum_linear_margin_gain_per_sample",per_sample),
                      ("full_step_A",A+delta_A),("full_step_target_latent",A@X+R)):
        near(prefix+":direction:"+key,direction[key],value)
    near(prefix+":actual_path_descent",direction_record["descent_bound"],descent)
    candidate_paths=sorted(directory.glob("candidate_*.npz"))
    check(prefix+":complete_candidate_grid",[int(path.stem.split("_")[-1]) for path in candidate_paths]
          == list(range(len(candidate_paths))))
    accepted_count=0
    final=None
    for path in candidate_paths:
        rec, arrays=read_shard(path)
        exponent=int(path.stem.split("_")[-1])
        alpha=2.**(-exponent)
        actual_A=A+alpha*delta_A
        target_z=A@X+alpha*R
        actual_z=actual_A@X
        target_p,target_physical,target_raw,_=chart(target_z,spec["chart"],protocol)
        new_p,new_physical,new_raw,_=chart(actual_z,spec["chart"],protocol)
        new_logits,new_pi,new_ce,new_margin,new_pairs=output(new_raw,B,bias,labels)
        for key,value in (
                ("candidate_A",actual_A),("target_latent",target_z),("actual_latent",actual_z),
                ("target_normalized_physical_probability",target_p),("target_physical",target_physical),
                ("target_raw",target_raw),("candidate_latent",actual_z),
                ("candidate_normalized_physical_probability",new_p),("candidate_physical",new_physical),
                ("candidate_raw",new_raw),("candidate_logits",new_logits),("candidate_class_probability",new_pi),
                ("candidate_ce",new_ce),("candidate_margin",new_margin),("candidate_pairs",np.asarray(new_pairs))):
            near(prefix+":"+path.stem+":"+key,arrays[key],value)
        ratio=float(np.min(np.minimum(new_p/p,(1-new_p)/(1-p))))
        norm=float(np.linalg.norm((actual_A-Aref)@L))
        margin_gain=new_margin-margin
        ce_gain=ce-new_ce
        armijo=protocol["backtracking"]["armijo_fraction"]*alpha*descent
        roundoff=protocol["checks"]["ce_roundoff_multiplier"]*np.finfo(np.float64).eps*max(1.,maxabs(ce))
        metrics={"half_slack_ratio":ratio,"cumulative_budget_norm":norm,
                 "realization_residual":maxabs(actual_z-target_z),
                 "protected_residual":maxabs((actual_A-A)@Q),
                 "raw_replay_residual":maxabs(new_raw-target_raw),
                 "minimum_actual_margin_gain":float(np.min(margin_gain)),
                 "minimum_actual_ce_gain":float(np.min(ce_gain)),
                 "mean_actual_ce_gain":float(np.mean(ce_gain)),
                 "required_armijo_gain":armijo,"ce_roundoff_allowance":roundoff}
        gates={"strict_half_slack":ratio>=.5-protocol["checks"]["half_slack_tolerance"],
               "cumulative_budget":norm<=rho+limit(rho),
               "latent_realization":metrics["realization_residual"]<=limit(actual_z,target_z),
               "protected_inputs":metrics["protected_residual"]<=limit(actual_A,A),
               "raw_replay":metrics["raw_replay_residual"]<=limit(new_raw,target_raw),
               "every_actual_margin_increases":bool(np.all(margin_gain>0)),
               "every_actual_ce_decreases":bool(np.all(ce_gain>0)),
               "mean_ce_armijo":float(np.mean(ce_gain))+roundoff>=armijo}
        check(prefix+":"+path.stem+":every_gate_replayed",rec["gates"]==gates)
        for key,value in metrics.items(): near(prefix+":"+path.stem+":"+key,rec["metrics"][key],value)
        near(prefix+":"+path.stem+":saved_margin_gain",arrays["actual_margin_gain"],margin_gain)
        near(prefix+":"+path.stem+":saved_ce_gain",arrays["actual_ce_gain"],ce_gain)
        actual_accepted=all(gates.values())
        check(prefix+":"+path.stem+":acceptance_status",(rec["status"]=="accepted")==actual_accepted)
        accepted_count+=int(actual_accepted)
        if actual_accepted:
            check(prefix+":first_acceptance_stops",path==candidate_paths[-1])
            final={"case_id":prefix,"status":summary["status"],"solver_calls":solver_calls,
                   "gamma":gamma,"alpha":alpha,"candidate_count":len(candidate_paths),
                   "mean_ce_before":float(np.mean(ce)),"mean_ce_after":float(np.mean(new_ce)),
                   "half_slack_ratio":ratio,"actual_budget_norm":norm,
                   "minimum_margin_gain":float(np.min(margin_gain)),
                   "delta_A_frobenius":float(np.linalg.norm(alpha*delta_A))}
    check(prefix+":single_accepted_candidate",accepted_count==1)
    if summary["status"]=="accepted":
        check(prefix+":summary_matches_saved_acceptance",final is not None and summary["alpha"]==final["alpha"])
    ledger=summary["ledger_before_final_manifest"]
    check(prefix+":costs_nonnegative",all(value>=0 for value in ledger["phase_seconds"].values())
          and ledger["unclassified_seconds"]>=0)
    check(prefix+":candidate_accounting",ledger["counts"]["finite_candidates_attempted"]==len(candidate_paths)
          and ledger["counts"]["finite_candidates_accepted"]==accepted_count)
    return final or {"case_id":prefix,"status":summary["status"],"solver_calls":solver_calls}


def thread_observation():
    import ctypes
    import os
    pools=[]
    paths=set()
    for line in Path("/proc/self/maps").read_text().splitlines():
        if "openblas" in line.lower() and "/" in line:
            paths.add(line[line.index("/"):])
    for path in sorted(paths):
        library=ctypes.CDLL(path)
        for symbol in ("openblas_get_num_threads","openblas_get_num_threads64_",
                       "scipy_openblas_get_num_threads","scipy_openblas_get_num_threads64_"):
            try:
                function=getattr(library,symbol)
                function.argtypes=[]
                function.restype=ctypes.c_int
                pools.append({"library":path,"getter":symbol,"threads":int(function())})
                break
            except AttributeError:
                continue
    return {"scope":"independent reviewer process, not historical original runner",
            "requested_OPENBLAS_NUM_THREADS":os.environ.get("OPENBLAS_NUM_THREADS"),
            "requested_OMP_NUM_THREADS":os.environ.get("OMP_NUM_THREADS"),
            "process_threads_observed":len(list(Path("/proc/self/task").iterdir())),
            "openblas_pools":pools}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--run-root",type=Path,required=True)
    parser.add_argument("--mathematical-source",type=Path,required=True)
    parser.add_argument("--environment-source",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--expected-tool-sha256",required=True)
    args=parser.parse_args()
    if file_hash(Path(__file__))!=args.expected_tool_sha256:
        raise ValueError("independent reviewer source hash mismatch")
    args.output.mkdir(parents=True,exist_ok=False)
    started=time.perf_counter()
    qualification=args.run_root/"qualification_v2"
    protocol=json.loads((qualification/"protocol_v1.json").read_text())
    paths=[path for path in args.run_root.rglob("*") if path.is_file()]
    identities=[]
    for package,manifest_name,expected in (
        (args.mathematical_source,"FROZEN_SOURCES_V1.json","28ec32abb6560d8e91133923488c0adffab8c3ea6570331b9c0ae3e8dd438c5c"),
        (args.environment_source,"FROZEN_ENVIRONMENT_V2.json","8559eaea282567a3a9a3bcf3fcd6a05bbbd4f18252acc80362021a5a7ccb5371")):
        manifest_path=package/manifest_name
        paths.append(manifest_path)
        check(manifest_name+":identity",file_hash(manifest_path)==expected)
        manifest=json.loads(manifest_path.read_text())
        for entry in manifest["files"]:
            path=(package/entry["path"]).resolve()
            paths.append(path)
            check(str(path)+":frozen_identity",path.stat().st_size==entry["bytes"] and file_hash(path)==entry["sha256"])
            identities.append({"path":str(path),"sha256":file_hash(path),"bytes":path.stat().st_size})
    paths=sorted(set(path.resolve() for path in paths))
    before={str(path):{"bytes":path.stat().st_size,"sha256":file_hash(path)} for path in paths}
    check("protocol_identity",file_hash(qualification/"protocol_v1.json")==
          "a68e80a898e9d3a83e86bf784c0a8ffaec5851f950082b78f2c7255fb6dd0b5b")
    wrapper=json.loads((args.run_root/"ENVIRONMENT_EXECUTION_V2.json").read_text())
    check("original_runner_exit_one_retained",wrapper["child_exit_code"]==1)
    check("original_global_summary_not_fabricated",not (qualification/"summary.json").exists())
    stderr=(args.run_root/"runner_stderr.txt").read_text()
    check("original_persistence_exception_retained",
          "checks_store.write" in stderr and "invalid or closed immutable record" in stderr)
    summaries=[]
    cost_phases={}
    for spec in protocol["cases"]:
        start_checks=len(CHECKS)
        try:
            result=review_case(spec,qualification/spec["id"],protocol)
            saved=json.loads((qualification/spec["id"]/"summary.json").read_text())
            for key,value in saved["ledger_before_final_manifest"]["phase_seconds"].items():
                cost_phases[key]=cost_phases.get(key,0.)+value
            result["review_checks_failed"]=sum(not item["passed"] for item in CHECKS[start_checks:])
            summaries.append(result)
        except Exception as error:
            check(spec["id"]+":review_completed",False,{"exception_type":type(error).__name__,"reason":str(error)})
            summaries.append({"case_id":spec["id"],"review_checks_failed":1,
                              "exception_type":type(error).__name__,"reason":str(error)})
    checks_directory=qualification/"qualification_checks"
    check("eleven_original_check_shards_retained",len(list(checks_directory.glob("*.npz")))==11)
    for spec in protocol["cases"][:-1]:
        record,arrays=read_shard(checks_directory/(spec["id"]+".npz"))
        check(spec["id"]+":original_check_passed",record["passed"] is True)
        check(spec["id"]+":original_check_case_identity",record["case_id"]==spec["id"])
        if spec.get("expected",{}).get("jacobian_check"):
            z=arrays["jacobian_latent"]
            own=chart(z,spec["chart"],protocol)[3][0]
            near(spec["id"]+":independent_analytic_jacobian",arrays["jacobian_analytic"],own)
            check(spec["id"]+":saved_finite_difference",
                  maxabs(arrays["jacobian_central_difference"]-own)<=protocol["checks"]["jacobian_absolute_tolerance"])
    check("last_check_shard_absent_after_name_rejection",not (checks_directory/"nonorthogonal_Q.npz").exists())
    native=json.loads((args.run_root/"ENVIRONMENT_RUNTIME_V2.json").read_text())
    vendor=args.run_root/"vendor"
    for relative,entry in native["vendor_files"].items():
        path=vendor/relative
        check("supplemental_vendor:"+relative,path.stat().st_size==entry["bytes"] and file_hash(path)==entry["sha256"])
    for name,expected in (("cffi","2.0.0"),("_cffi_backend","2.0.0"),("pycparser","2.23")):
        record=native["module_identities"][name]
        check("native_import:"+name,record["version"]==expected
              and file_hash(Path(record["origin"]))==record["origin_sha256"])
    after={str(path):{"bytes":path.stat().st_size,"sha256":file_hash(path)} for path in paths}
    check("every_read_source_and_result_file_unchanged",before==after)
    failed=sum(not item["passed"] for item in CHECKS)
    report={"schema":"hcsn.exact-latent-socp.independent-recovery.v2",
            "reviewer_sha256":args.expected_tool_sha256,"solver_calls_during_review":0,
            "original_driver_completed":False,"original_driver_exit_code":1,
            "original_driver_global_summary_exists":False,
            "recovery_does_not_modify_original_outputs":True,
            "passed_checks":len(CHECKS)-failed,"failed_checks":failed,
            "mathematical_cases_meet_frozen_conditions":failed==0 and len(summaries)==12,
            "original_operational_completion_gate_passed":False,
            "case_summaries":summaries,"checks":CHECKS,"source_identities":identities,
            "read_files_before_and_after":before,"unchanged_read_files":len(before),
            "case_phase_seconds_before_each_final_case_manifest":cost_phases,
            "cost_limit":"Per-case final-manifest snapshots are lower bounds. Original-runner process wall includes imports, all cases, persistence and fatal exception. Missing driver final ledger is not reconstructed as exact.",
            "wrapper_phases":wrapper["phases"],"wrapper_wall_before_final_summary":wrapper["wall_seconds_before_final_summary"],
            "threads":thread_observation(),"review_wall_before_report":time.perf_counter()-started}
    with (args.output/"INDEPENDENT_RECOVERY_V2.json").open("x") as handle:
        handle.write(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False)+"\n")
    print(json.dumps({"passed_checks":report["passed_checks"],"failed_checks":failed,
                      "mathematical_cases_meet_frozen_conditions":report["mathematical_cases_meet_frozen_conditions"],
                      "unchanged_read_files":len(before),"case_summaries":summaries,
                      "threads":report["threads"],"review_wall_after_report":time.perf_counter()-started},allow_nan=False))
    return 0 if failed==0 else 1


if __name__=="__main__":
    raise SystemExit(main())
