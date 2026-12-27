"""One V2 developmental case_03 matrix experiment on an owned CPU fallback task.

The same preexposed case follows a retained V1 failure, not independent confirmation.
This is not the three-case actual-model protocol. Never install a model, retry a
rejected solve, refit H/P/Z, buffer rho, or promote F64 diagnostics to proofs.
"""
import datetime
import hashlib
import importlib.metadata
import importlib.util
import json
import math
import os
from pathlib import Path
import platform
import resource
import signal
import sys
import time
import traceback
import urllib.request
import zipfile

def digest(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for b in iter(lambda:f.read(1048576), b""):
            h.update(b)
    return h.hexdigest()

def write_json(name,value):
    with Path(name).open("x") as f:
        json.dump(value,f,indent=2,allow_nan=False)
        f.write("\n")

def safe(value):
    if isinstance(value,dict): return {k:safe(v) for k,v in value.items()}
    if isinstance(value,(tuple,list)): return [safe(v) for v in value]
    if hasattr(value,"tolist"): return safe(value.tolist())
    if isinstance(value,float) and not math.isfinite(value):
        return {"nonfinite_float":repr(value)}
    return value

def load_bound(name,source_hashes):
    path=Path(name+".py")
    if digest(path)!=source_hashes[path.name]:
        raise ValueError("frozen dependency changed before import: "+path.name)
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec)
    sys.modules[name]=module
    spec.loader.exec_module(module)
    return module

def main(protocol):
    started=time.monotonic()
    cpu_started=time.process_time()
    write_json("STARTED.json",{"protocol":protocol["id"],"utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),
                             "scientific_solver_calls_before_this_task":0})
    write_json("RUN_PROTOCOL.json",protocol)
    result={"schema":"pft.rog-case03-array-result.v2","protocol":protocol["id"],"complete":False,
            "scope":protocol["scope"],"execution_provider":"rog_cpu_fallback","phases":{},"new_model_loads":0,"new_model_forwards":0,
            "new_network_backprop_calls":0,"floor_solver_calls":0,"same_q_solver_calls":0,
            "no_probability_buffer_or_posthoc_retry":True,"same_case_development_only":True,
            "V1_failure_preserved":True,"original_space_dual_is_diagnostic_only":True,"integrity_errors":[]}
    limits=None
    old_handler=None
    old_seterr=None
    np=None
    input_path=Path("COORDINATOR_INPUTS.npz")
    progress_path=Path("PROGRESS.jsonl")
    def progress(stage):
        event={"stage":stage,"wall_seconds":time.monotonic()-started}
        with progress_path.open("a") as f:
            f.write(json.dumps(event)+"\n")
            f.flush()
            os.fsync(f.fileno())
        print(json.dumps(event),flush=True)
    def stage(name,fn):
        if name in result["phases"]: raise ValueError("stage replay prohibited")
        progress(name+":start")
        t,c=time.monotonic(),time.process_time()
        record={"complete":False}
        result["phases"][name]=record
        try:
            v=fn()
            record["complete"]=True
            return v
        finally:
            record["wall_seconds"]=time.monotonic()-t
            record["process_cpu_seconds"]=time.process_time()-c
            progress(name+":stop")
    def timeout_handler(signum,frame):
        raise TimeoutError("registered 540s task soft stop")
    try:
        for key in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
            os.environ[key]="1"
        old_handler=signal.signal(signal.SIGALRM,timeout_handler)
        signal.setitimer(signal.ITIMER_REAL,protocol["soft_stop_seconds"])
        import numpy as np
        import scipy
        from scipy.special import logsumexp
        from threadpoolctl import threadpool_limits,threadpool_info
        limits=threadpool_limits(limits=1)
        old_seterr=np.seterr(over="raise",invalid="raise",divide="raise")
        result["environment"]={"python":sys.version,"numpy":np.__version__,"scipy":scipy.__version__,
            "threadpoolctl":importlib.metadata.version("threadpoolctl"),"platform":platform.platform(),
            "cpu_count":os.cpu_count(),"affinity":sorted(os.sched_getaffinity(0)) if hasattr(os,"sched_getaffinity") else None,
            "threadpools":threadpool_info(),"GPU_requested":False,"matrix_BLAS_threads":1}
        result["source_hashes_observed"]={name:digest(name) for name in protocol["source_sha256"]}
        if result["source_hashes_observed"]!=protocol["source_sha256"]:
            raise ValueError("pre-import source freeze differs")
        load_bound("newton_cg_refinement",protocol["source_sha256"])
        floor=load_bound("path_probability_floor",protocol["source_sha256"])
        baseline=load_bound("probability_boundary",protocol["source_sha256"])
        dual=load_bound("original_space_dual",protocol["source_sha256"])
        def download():
            h=hashlib.sha256();n=0
            with urllib.request.urlopen(protocol["input_url"],timeout=120) as source,input_path.open("xb") as dest:
                while True:
                    block=source.read(1048576)
                    if not block: break
                    n+=len(block)
                    if n>protocol["input_download_max_bytes"]: raise ValueError("input download cap exceeded")
                    dest.write(block);h.update(block)
            if h.hexdigest()!=protocol["input_sha256"] or n!=protocol["input_bytes"]:
                raise ValueError("exact registered public NPZ bytes differ")
            return {"bytes":n,"sha256":h.hexdigest()}
        result["input_download"]=stage("pinned_input_download",download)
        def arrays_read():
            with zipfile.ZipFile(input_path) as zf:
                if sum(i.file_size for i in zf.infolist())>protocol["input_expanded_max_bytes"]:
                    raise ValueError("NPZ expanded byte cap exceeded")
            with np.load(input_path,allow_pickle=False) as a:
                return {name:a[name].copy() for name in a.files}
        arrays=stage("fixed_arrays_read",arrays_read)
        specs={"hidden":((33,128),"float64"),"protection":((16,128),"float64"),
            "logits":((33,50304),"float64"),"targets":((33,),"int64"),"writable":((28,),"int64"),
            "parent_rows":((28,128),"float32"),"offline_update":((128,28),"float64")}
        if set(arrays)!=set(specs): raise ValueError("fixed NPZ member set differs")
        for name,(shape,dtype) in specs.items():
            if arrays[name].shape!=shape or arrays[name].dtype!=np.dtype(dtype) or not np.isfinite(arrays[name]).all():
                raise ValueError("fixed NPZ shape/dtype/finiteness differs: "+name)
        h,p,z,y,tokens=(arrays[n] for n in ("hidden","protection","logits","targets","writable"))
        if not np.array_equal(tokens,np.unique(y)) or y[-1]!=0:
            raise ValueError("registered target token identities differ")
        def adigest(a): return hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()
        result["arrays"]={name:{"shape":list(a.shape),"dtype":str(a.dtype),"sha256":adigest(a)} for name,a in arrays.items()}
        result["input_design"]={"source":"bitwise registered COORDINATOR_INPUTS.npz H/P/Z",
            "new_head_products":0,"same_full_vocabulary_Z_used_by_both_methods":True,
            "rho":protocol["rho"],"metric":"identity","case":"case_03",
            "preexposed_case_no_generalization_claim":True}
        def measure(update):
            current=z.copy()
            if update is not None: current[:,tokens]+=h@update
            relative=current-current[np.arange(len(y)),y,None]
            nlls=logsumexp(relative,axis=1)
            loss=float(np.sum(nlls))
            probability=float(math.exp(-loss))
            alpha=-math.log(protocol["rho"])
            pu=0. if update is None else float(np.max(np.abs(p@update),initial=0.))
            energy=0. if update is None else float(np.sum(update*update)/2)
            return {"complete_vocabulary_nll":loss,"nll_minus_alpha":loss-alpha,
                "path_probability_F64":probability,"conditional_target_probabilities_F64":np.exp(-nlls).tolist(),
                "strict_loss_floor_passed":bool(loss<=alpha),"strict_probability_floor_passed":bool(probability>=protocol["rho"]),
                "strict_path_floor_passed":bool(loss<=alpha and probability>=protocol["rho"]),
                "max_abs_original_P_U":pu,"protection_tolerance_passed":bool(pu<=1e-8),
                "identity_energy":energy,"teacher_top1":current.argmax(axis=1).tolist(),
                "full_vocabulary_logits_sha256":adigest(current),"actual_model_evaluated":False}
        result["parent"]=stage("parent_full_vocabulary_metrics",lambda:measure(None))
        q=np.full(len(y),math.exp(math.log(protocol["rho"])/len(y)),dtype=np.float64)
        boundary=stage("same_q_boundary_construction",lambda:baseline.token_probability_boundary(z,y,tokens,q))
        decomposition=stage("same_q_protected_decomposition",lambda:baseline.decompose_protected(h,p,relative_rank_cutoff=1e-12))
        result["same_q_solver_calls"]+=1
        reference=stage("same_q_solve",lambda:decomposition.solve(boundary.logit_target))
        reference_u=reference["increment"]
        ref_metrics=stage("same_q_independent_complete_vocabulary_check",lambda:measure(reference_u))
        ref_metrics.update(relative_boundary_residual=float(np.linalg.norm(h@reference_u-boundary.logit_target)/max(1.,np.linalg.norm(boundary.logit_target))),
            desired_per_token_probability=float(q[0]),same_H_P_Z_tokens_rho_identity_metric=True,
            strict_boundary_rounding_failure_preserved=True,
            solver_diagnostics={k:safe(v) for k,v in reference.items() if k not in ("increment","target_residual","preservation_residual")})
        result["same_problem_exact_q"]=ref_metrics
        result["floor_solver_calls"]+=1
        update,solver=stage("frozen_probability_floor_solve",lambda:floor.solve_probability_floor(
            h,z,y,tokens,protection=p,metric=None,rho=protocol["rho"],**protocol["solver_options"]))
        write_json("FLOOR_SOLVER.json",safe(solver))
        result["floor_solver"]={"accepted":bool(solver["accepted"]),"status":solver["status"],
            "counts":solver["counts"],"file":"FLOOR_SOLVER.json","sha256":digest("FLOOR_SOLVER.json")}
        terminal=solver.get("terminal_candidate_audit",{})
        candidate=None
        if terminal.get("available"):
            candidate=np.asarray(terminal["update"],dtype=np.float64)
            if candidate.shape!=(128,28) or not np.isfinite(candidate).all():
                raise ValueError("retained terminal candidate contract differs")
        if bool(solver["accepted"])!=(update is not None):
            raise ValueError("solver accepted flag and returned candidate differ")
        if update is not None:
            if candidate is None or adigest(update)!=adigest(candidate):
                raise ValueError("retained candidate differs from accepted returned U")
        output_arrays={"same_q_update":reference_u,"targets":y,"writable":tokens}
        if update is not None: output_arrays["floor_update"]=update
        if candidate is not None:
            output_arrays["terminal_floor_candidate"]=candidate
            output_arrays["terminal_reduced_coordinates"]=np.asarray(terminal["reduced_coordinates"],dtype=np.float64)
        with Path("PROPOSALS.npz").open("xb") as f:
            np.savez_compressed(f,**output_arrays)
        result["proposals"]={"sha256":digest("PROPOSALS.npz"),"bytes":Path("PROPOSALS.npz").stat().st_size,
            "array_sha256":{k:adigest(v) for k,v in output_arrays.items()},
            "terminal_candidate_is_not_automatically_accepted":True}
        result["array_candidate_accepted"]=False
        result["no_accepted_candidate_is_not_general_infeasibility"]=True
        if candidate is None:
            result["floor_independent_checks"]=None
            result["original_space_dual"]=None
            result["independent_diagnostic_absence_reason"]="no finite candidate reached original final gates"
        else:
            checks=stage("terminal_floor_independent_complete_vocabulary_check",lambda:measure(candidate))
            result["floor_independent_checks"]=checks
            result["original_space_dual"]=stage("terminal_original_space_dual_diagnostic",lambda:dual.original_space_dual(
                h,z,y,tokens,candidate,solver["multiplier"],protection=p,metric=None,rho=protocol["rho"]))
            result["array_candidate_accepted"]=bool(solver["accepted"] and update is not None
                and checks["strict_path_floor_passed"] and checks["protection_tolerance_passed"])
            ratio=checks["identity_energy"]/ref_metrics["identity_energy"]
            result["energy_comparison"]={"terminal_floor_over_same_q":ratio,"fraction_reduction":1-ratio,
                "terminal_candidate_accepted":result["array_candidate_accepted"],
                "same_q_strictly_feasible_F64":bool(ref_metrics["strict_path_floor_passed"] and ref_metrics["protection_tolerance_passed"]),
                "ratio_is_descriptive_if_either_candidate_rejected":True,"not_a_wall_time_speedup_claim":True}
        result["complete"]=True
    except BaseException as error:
        result["error"]={"type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc()}
        result["complete"]=False
    finally:
        if old_handler is not None:
            signal.setitimer(signal.ITIMER_REAL,0)
            signal.signal(signal.SIGALRM,old_handler)
        for name,expected in protocol["source_sha256"].items():
            try:
                if digest(name)!=expected: result["integrity_errors"].append("source changed: "+name)
            except BaseException as e: result["integrity_errors"].append("source recheck failed: "+name+": "+repr(e))
        try:
            if not input_path.exists() or digest(input_path)!=protocol["input_sha256"]:
                result["integrity_errors"].append("pinned input missing or changed at terminal")
        except BaseException as e: result["integrity_errors"].append("input recheck failed: "+repr(e))
        result["wall_seconds"]=time.monotonic()-started
        result["process_cpu_seconds"]=time.process_time()-cpu_started
        result["peak_rss_KiB_linux"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        result["finished_utc"]=datetime.datetime.now(datetime.timezone.utc).isoformat()
        result["source_and_input_unchanged"]=not result["integrity_errors"]
        if result["integrity_errors"]: result["complete"]=False
        result["scientific_success"]=bool(result["complete"] and result.get("array_candidate_accepted"))
        write_json("RESULTS.json",safe(result))
        if limits is not None: limits.restore_original_limits()
        if old_seterr is not None: np.seterr(**old_seterr)
    print(json.dumps({"complete":result["complete"],"scientific_success":result["scientific_success"],
        "floor_solver":result.get("floor_solver"),"wall_seconds":result["wall_seconds"]}),flush=True)
    return result
