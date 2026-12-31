"""Bounded, source-bound first-layer Jacobian diagnostic on frozen arrays."""
import os, resource, signal, time
START, CPU_START = time.monotonic(), time.process_time()
for key in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[key]="1"
resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,2*1024**3))
resource.setrlimit(resource.RLIMIT_CPU,(60,60))
resource.setrlimit(resource.RLIMIT_FSIZE,(1024**2,1024**2))
resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
os.umask(0o077)
def timeout(signum, frame): raise TimeoutError("120 second analytic diagnostic deadline")
signal.signal(signal.SIGALRM,timeout)
signal.alarm(120)
import argparse, hashlib, importlib.metadata, json, math, sys, types
from pathlib import Path
sys.dont_write_bytecode=True
COUNTS={key:0 for key in (
    "base_preactivation_batches_returned","analytic_baseline_option_points",
    "validated_analytic_baseline_option_points","protected_gram_attempts",
    "protected_gram_returns","physical_check_returns","model_loads",
    "torch_module_forward_calls","encoder_forwards","actual_fp32_suffix_forward_calls",
    "nonlinear_candidate_evaluations")}
def digest(raw): return hashlib.sha256(raw).hexdigest()
def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def strict_json(raw):
    def unique(pairs):
        result={}
        for key,value in pairs:
            if key in result: raise ValueError("Duplicate JSON field")
            result[key]=value
        return result
    return json.loads(raw,object_pairs_hook=unique,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError("Nonfinite JSON")))
def verified_module(name,raw,path):
    module=types.ModuleType(name);module.__file__=str(path)
    exec(compile(raw,str(path),"exec"),module.__dict__)
    return module
def stack(data,suffix):
    return np.concatenate([data[part+"_"+suffix].reshape(-1,data[part+"_"+suffix].shape[-1])
        for part in ("training","protection")],axis=0).astype(np.float64)
def analyze_parent(parent,data,heads,full,protocol,core):
    prefix=parent+"__"; atol=protocol["numerical_atol"]
    u=stack(data,"scorer1_input")
    W=full["base_scorer1_weight"].astype(np.float64)
    bias=full["base_scorer1_bias"].astype(np.float64)
    A=heads[prefix+"scorer1_A"].astype(np.float64)
    B=heads[prefix+"scorer1_B"].astype(np.float64)
    w=(heads["base_scorer3_weight"].astype(np.float64)+
       heads[prefix+"scorer3_B"].astype(np.float64) @
       heads[prefix+"scorer3_A"].astype(np.float64)).reshape(768)
    base_a=u @ W.T+bias
    COUNTS["base_preactivation_batches_returned"]+=1
    a=base_a.copy();a[:,:4]+=(u @ A.T) @ B.T
    g,derivative=core.gelu_and_derivative(a)
    real_logits=g @ w+float(heads["base_scorer3_bias"][0])
    COUNTS["analytic_baseline_option_points"]+=len(u)
    baseline_errors={
        "base_first_four_preactivation":float(np.max(np.abs(base_a[:,:4]-stack(data,"scorer1_base_preactivation")))),
        "combined_first_four_preactivation":float(np.max(np.abs(a[:,:4]-stack(data,"scorer1_preactivation")))),
        "all_post_gelu_features":float(np.max(np.abs(g-stack(data,"features")))),
        "all_price_logits":float(np.max(np.abs(real_logits-stack(data,"logits").ravel())))}
    audit={"baseline_semantics":{"errors_max_abs":baseline_errors,"absolute_tolerance":atol,
        "relative_tolerance":0,"scope":"F64 real parameter interpretation versus actual captured F32 values"},
        "spaces":{}}
    if not all(np.isfinite(x).all() for x in (base_a,a,g,derivative,real_logits)):
        raise FloatingPointError("Nonfinite baseline calculation")
    if any(value>atol for value in baseline_errors.values()):
        audit["status"]="BASELINE_SEMANTIC_CHECK_FAILED";return audit
    COUNTS["validated_analytic_baseline_option_points"]+=len(u)
    c=derivative*w[None,:]
    parent_logits=data["training_logits"].astype(np.float64)
    labels=data["training_labels"];target=parent_logits.copy()
    for i,label in enumerate(labels):
        other=np.delete(parent_logits[i],label)
        target[i,label]=max(parent_logits[i,label],float(other.max())+protocol["margin"])
    residual=(target-parent_logits).ravel()
    norms=heads[prefix+"parent_layer_base_squared"]
    cap=min(.005*math.sqrt(float(norms[0])),.0025*math.sqrt(float(norms.sum())))
    left,singular,right=np.linalg.svd(B,full_matrices=False)
    keep=singular>protocol["gram_eigen_relative"]*float(singular.max(initial=0.))
    Q=left[:,keep]; s=singular[keep]; v=right[keep].T
    audit["fixed_B"]={"rank":int(keep.sum()),"singular_values":singular.tolist(),
        "active_physical_rows":[0,1,2,3],
        "metric":"orthonormal image coordinates; physical norm of B delta_A",
        "full_768_row_edit_represented":False}
    spaces=[
        ("old_four_rows_matrix_relaxation",c[:,:4],np.arange(4),False),
        ("full_768_rows_matrix_relaxation",c,np.arange(768),False),
        ("fixed_parent_B_realizable_space",c[:,:4] @ Q,np.arange(4),True)]
    for name,coordinates,rows,fixed_B in spaces:
        COUNTS["protected_gram_attempts"]+=1
        try:
            delta,schur,gram=core.protected_equality_delta(u,coordinates,residual,protocol["gram_eigen_relative"])
            COUNTS["protected_gram_returns"]+=1
            realization=None
            if fixed_B:
                delta_A=(v/s[None,:]) @ delta
                physical=B @ delta_A
                realization={"physical_reconstruction_max_abs":float(np.max(np.abs(physical-Q @ delta),initial=0.)),
                    "factor_delta_A_frobenius_diagnostic_only":float(np.linalg.norm(delta_A)),
                    "factor_float32_rounding_checked":False,"candidate_adapter_saved":False}
            else: physical=delta
            result=core.inspect_physical_delta(u,c,w,rows,physical,parent_logits,target,labels,cap,schur,atol)
            COUNTS["physical_check_returns"]+=1
            result["norm_to_radius_ratio"]=result["physical_delta_frobenius"]/cap
            result["gram"]=gram;result["status"]="NUMERICAL_LINEARIZATION_DIAGNOSTIC_COMPLETE"
            result["fixed_B_realization"]=realization
            result["rank_two_new_adapter_constraint_enforced"]=fixed_B
            if realization and realization["physical_reconstruction_max_abs"]>atol:
                result["status"]="NUMERICAL_FACTORIZATION_UNRESOLVED"
                result["linearized_equality_target_verified_numerically"]=False
            audit["spaces"][name]=result
        except (FloatingPointError,ValueError,np.linalg.LinAlgError) as error:
            audit["spaces"][name]={"status":"NUMERICAL_SUBSPACE_UNRESOLVED",
                "error_type":type(error).__name__,"error":str(error)[:500],
                "failure_audit":getattr(error,"audit",None),
                "accepted_port":False,"production_adopted":False}
    audit["status"]="LINEARIZATION_DIAGNOSTICS_ATTEMPTED"
    audit["target"]="fixed raise-correct-logit equality; failure does not imply margin infeasibility"
    audit["original_first_layer_radius"]=cap
    return audit

def execute(args,report):
    global np
    raw=Path(args.protocol).read_bytes()
    if len(raw)>128*1024 or digest(raw)!=args.protocol_sha256: raise ValueError("Protocol SHA or size mismatch")
    protocol=strict_json(raw)
    if protocol["schema"]!="pft.full-scorer1-jacobian-diagnostic.v2": raise ValueError("Protocol schema")
    if (protocol["margin"],protocol["numerical_atol"],protocol["gram_eigen_relative"])!=(.01,1e-5,1e-12):
        raise ValueError("Frozen numerical policy changed")
    names={"run_diagnostic.py","jacobian_core.py","input_contract.py"}
    if set(protocol["source_files_sha256"])!=names: raise ValueError("Source inventory changed")
    source_root=Path(__file__).resolve().parent;sources={}
    for name in names:
        data=(source_root/name).read_bytes()
        if len(data)>128*1024 or digest(data)!=protocol["source_files_sha256"][name]:
            raise ValueError("Source bytes changed: "+name)
        sources[name]=data
    report["source_files_sha256"]=protocol["source_files_sha256"]
    report["numpy_distribution_version"]=importlib.metadata.version("numpy")
    if report["numpy_distribution_version"]!=protocol["expected_numpy_version"]:
        raise ValueError("Frozen NumPy version unavailable")
    import numpy as np
    if np.__version__!=protocol["expected_numpy_version"]: raise ValueError("NumPy import differs")
    if len(list(Path("/proc/self/task").iterdir()))!=1: raise ValueError("Non-single-thread runtime")
    core=verified_module("bound_jacobian_core",sources["jacobian_core.py"],source_root/"jacobian_core.py")
    contract=verified_module("bound_input_contract",sources["input_contract.py"],source_root/"input_contract.py")
    artifact_names={"configured_parent.features.private.npz","latest_retained.features.private.npz",
        "head_weights.private.npz","full_scorer1_base.private.npz"}
    if set(protocol["artifacts"])!=artifact_names: raise ValueError("Artifact inventory changed")
    if sum(x["bytes"] for x in protocol["artifacts"].values())>8*1024**2: raise ValueError("Total artifact input bound")
    for name,spec in protocol["artifacts"].items():
        if spec["bytes"]>4*1024**2 or (Path(args.input)/name).stat().st_size!=spec["bytes"]:
            raise ValueError("Individual artifact input bound")
    bundles={name:contract.verified_npz(args.input,name,protocol) for name in artifact_names}
    heads=bundles["head_weights.private.npz"];full=bundles["full_scorer1_base.private.npz"]
    contract.validate_heads(heads)
    if set(full)!={"base_scorer1_weight","base_scorer1_bias","binding_json"}: raise ValueError("Full head inventory")
    contract.array_contract(full,"base_scorer1_weight",(768,768),"float32")
    contract.array_contract(full,"base_scorer1_bias",(768,),"float32")
    full_binding=contract.binding(full["binding_json"])
    for key,expected in {
        "schema":"pft.full-scorer1-base-projection.v1",
        "base_canonical_identity":protocol["base_id"],
        "model_sha256":protocol["full_base_model_sha256"],
        "source_sha256":protocol["full_head_extractor_sha256"],
        "bias_edit_authorized":False,"whole_model_file_hashed":True}.items():
        if full_binding.get(key)!=expected: raise ValueError("Full head identity mismatch: "+key)
    original=full_binding["existing_feature_source"]
    if original["v3_extractor_sha256"]!=protocol["feature_extractor_sha256"]:
        raise ValueError("Full head and old feature sources differ")
    for name in artifact_names-{"full_scorer1_base.private.npz"}:
        if original["actual_artifact_sha256"][name]!=protocol["artifacts"][name]["sha256"]:
            raise ValueError("Full head artifact lineage differs")
    if original["actual_artifact_sha256"]["terminal.private.json"]!=protocol["original_terminal_sha256"]:
        raise ValueError("Original terminal binding differs")
    for array,key in (("base_scorer1_weight","scorer.1.weight"),("base_scorer1_bias","scorer.1.bias")):
        if digest(full[array].tobytes())!=full_binding["tensors"][key]["float32_sha256"]:
            raise ValueError("Full tensor payload differs")
    if (full["base_scorer1_weight"][:4].tobytes()!=heads["base_scorer1_weight_rows"].tobytes()
        or full["base_scorer1_bias"][:4].tobytes()!=heads["base_scorer1_bias_rows"].tobytes()):
        raise ValueError("Original first-four weight/bias bytes differ")
    for parent in contract.PARENTS:
        contract.validate_parent(parent,bundles[parent+".features.private.npz"],heads,protocol)
    report["input_integrity"]="FOUR_ARTIFACTS_AND_BOTH_PARENT_BINDINGS_VERIFIED"
    report["artifacts"]=protocol["artifacts"]
    for parent in contract.PARENTS:
        report["parents"][parent]=analyze_parent(parent,bundles[parent+".features.private.npz"],
                                               heads,full,protocol,core)
    report["status"]="ANALYTIC_DIAGNOSTICS_ATTEMPTED"
    if any(p["status"]=="BASELINE_SEMANTIC_CHECK_FAILED" for p in report["parents"].values()):
        report["status"]="BASELINE_SEMANTICS_UNRESOLVED"
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--input",required=True);parser.add_argument("--protocol",required=True)
    parser.add_argument("--protocol-sha256",required=True);parser.add_argument("--output",required=True)
    args=parser.parse_args()
    output=Path(args.output).resolve();input_root=Path(args.input).resolve()
    if output==input_root or input_root in output.parents:
        raise ValueError("Output must be independent of frozen input")
    output.mkdir(mode=0o700,parents=False,exist_ok=False)
    report={"schema":"pft.full-scorer1-jacobian-result.v2","status":"STARTED",
        "protocol_sha256":args.protocol_sha256,"parents":{},"work_counts":COUNTS,
        "python_version":sys.version,"executable":sys.executable,
        "scientific_scope":"continuous real GELU linearization anchored to captured parent logits",
        "candidate_saved":False,"accepted_port":False,"production_adopted":False,
        "fp32_candidate_checked":False,"action_quality_checked":False,
        "expanded_deployment_profile_qualified":False}
    exit_code=0
    try: execute(args,report)
    except Exception as error:
        report["status"]="FAILED_OR_UNRESOLVED";report["error_type"]=type(error).__name__
        report["error"]=str(error)[:1000];exit_code=1
    report["torch_imported"]="torch" in sys.modules
    report["numpy_imported"]="numpy" in sys.modules
    if report["torch_imported"]: report["status"]="UNEXPECTED_TORCH_IMPORT";exit_code=1
    report["cost"]={"wall_seconds":time.monotonic()-START,"cpu_seconds":time.process_time()-CPU_START,
        "max_rss_bytes":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024}
    report["limits"]={"RLIMIT_AS":list(resource.getrlimit(resource.RLIMIT_AS)),
        "RLIMIT_CPU":list(resource.getrlimit(resource.RLIMIT_CPU)),
        "RLIMIT_FSIZE":list(resource.getrlimit(resource.RLIMIT_FSIZE)),
        "wall_seconds":120,"affinity":sorted(os.sched_getaffinity(0)),
        "os_threads":len(list(Path("/proc/self/task").iterdir()))}
    try:
        data=canonical(report)+b"\n"
        if len(data)>1024**2: raise ValueError("Report exceeds fixed output bound")
        with (output/"JACOBIAN_RESULTS.private.json").open("xb") as stream:
            if stream.write(data)!=len(data): raise OSError("Short report write")
        print(json.dumps({"status":report["status"],"work_counts":COUNTS,
            "result_sha256":digest(data),"result_bytes":len(data),"cost":report["cost"]},sort_keys=True))
    except Exception as error:
        fallback={"status":"TERMINAL_WRITE_FAILED","observed_status":report["status"],
            "work_counts":COUNTS,"write_error_type":type(error).__name__}
        os.write(2,b"PFT_JACOBIAN_TERMINAL "+canonical(fallback)+b"\n");exit_code=1
    return exit_code
if __name__=="__main__": raise SystemExit(main())
