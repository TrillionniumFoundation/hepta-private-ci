"""Read-only byte, packet and scalar review; no imports from the scientific source."""
import base64, hashlib, json, math, struct
from pathlib import Path
RUN = Path("/dev/shm/pft-aa90530a-functional-kl-distributed-v1/synthetic_run_v1")
OUT = Path(__file__).parent
SOURCE = Path("/dev/shm/pft-functional-quality-aa90530a/repo/research/pft_boundary_solver_20261214/continuation_20261220/path_probability_floor/functional_kl_distributed_v1")
checks=[]
def check(name, ok):
    checks.append({"name":name,"passed":bool(ok)})
def read(rel):
    return json.loads((RUN/rel).read_text())
def sha(b):
    return hashlib.sha256(b).hexdigest()
def canonical(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def close(a,b):
    return abs(a-b)<=1e-12*max(1.,abs(a),abs(b))
r=read("RESULTS.json"); t=read("CONTROLLER_TERMINAL.json"); env=read("ENVIRONMENT.json")
check("controller accepted exit zero",t["accepted"] and t["complete"] and t["worker_exit_code"]==0 and not t["timed_out"])
check("single launch no retry",t["operator_launches"]==1 and t["worker_launches"]==1 and t["scientific_retries"]==0)
check("worker report hash",sha((RUN/"RESULTS.json").read_bytes())==t["worker_result_sha256"])
check("source commit and freeze",r["source_commit"]==t["source_commit"]=="6855806eb6544542fcc0c2e581d0cfa0b826d143" and r["source_freeze_sha256"]==t["source_freeze_sha256"]=="04d81a7c0714e82652f5819417aea5c3677820181470147d7b1070393f879300")
check("accepted worker complete",r["accepted"] and r["complete"] and r["all_registered_positive_phases_completed"])
check("two confirmed solver calls",r["solver_arm_launch_attempts"]==r["solver_calls"]==r["solver_invocations_confirmed_by_return"]==2 and r["solver_unresolved_arms"]==[])
check("owner counts",r["owner_function_calls"]=={"geometry_owner":6,"main_owner":12})
check("no physical model quality or speed result",r["physical_hosts"]==r["physical_owner_jobs"]==r["new_model_forwards"]==0 and r["network_wire_bytes"] is None and r["full_training_speedup"] is None and r["quality_generalization_claim"] is None)
check("single CPU and BLAS",len(env["CPU_affinity"])==1 and all(x["num_threads"]==1 for x in env["threadpools"]))
check("numerical environment",env["numpy"]=="2.3.5" and env["scipy"]=="1.17.0")
for x in r["source_identities_after"]:
    b=(SOURCE/x["path"]).read_bytes()
    check("source identity "+x["path"],len(b)==x["bytes"] and sha(b)==x["sha256"])
check("controller and worker source identities agree",r["source_identities_after"]==t["sources_after"] and t["sources_unchanged"] and r["imported_source_not_changed"])
check("eighteen invalid controls",len(r["invalid_controls"])==18)
for x in r["invalid_controls"]:
    check("invalid control "+x["name"],x["passed"] and x["error_type"] in x["expected_types"] and x["expected_error_text"] in x["error"])
f=r["distributed_original"]; independent=read("INDEPENDENT_ORIGINAL_AUDIT.json"); cmp=read("COMPARISON.json")
check("raw final record matches worker report",read("main/FINAL_ORIGINAL.json")["body"]["payload"]==f)
check("raw comparison matches worker report",cmp==r["comparison"])
for label,obj in (("distributed original",f),("independent original",independent),("comparison",cmp)):
    check(label+" accepted",obj["accepted"])
    for k,v in obj["gates"].items():check(label+" gate "+k,v)
check("unbuffered original probability and loss",f["path_probability_F64"]>=.8 and f["path_loss"]<=-math.log(.8))
check("path exponential",close(math.exp(-f["path_loss"]),f["path_probability_F64"]))
check("objective energy plus KL",close(f["objective"],f["energy"]+.7*f["calibration_KL"]))
lower=f["objective"]+f["multiplier"]*(f["path_loss"]-f["alpha"])+f["equality_dual_term_retained"]-.5*f["Q_inverse_gradient_squared_sum"]
check("actual lower bound arithmetic",close(lower,f["selected_original_lower_diagnostic"]))
check("original gap arithmetic",close(f["objective"]-max(0.,lower),f["ordinary_F64_duality_gap"]))
check("owner gradient squares sum",close(sum(f["owner_Q_inverse_gradient_squared"]),f["Q_inverse_gradient_squared_sum"]))
check("weighted stationary norm arithmetic",close(math.sqrt(f["Q_inverse_gradient_squared_sum"]),f["original_Q_inverse_stationarity_norm"]))
check("global protection probe",read("GLOBAL_PROTECTION_PROBE.json")["passed"] and read("GLOBAL_PROTECTION_PROBE.json")["local_zero_constraints_would_remove_this_global_feasible_direction"])
timing_names=[x["name"] for x in r["timings"]]
check("central reference after sealed aggregate and original audit",timing_names.index("main/aggregate")<timing_names.index("independent_original_audit")<timing_names.index("central_complete_KL"))
packet_bytes=0; encoded=0; decoded_arrays=0
def visit(x,label):
    global decoded_arrays
    if isinstance(x,dict):
        if set(x)=={"body","sha256"}:
            check("packet body hash "+label,sha(canonical(x["body"]))==x["sha256"])
        if set(x)=={"dtype","shape","sha256","data_base64"}:
            b=base64.b64decode(x["data_base64"],validate=True)
            n=math.prod(x["shape"])
            check("encoded F64 identity "+label,x["dtype"]=="<f8" and len(b)==8*n and sha(b)==x["sha256"])
            check("encoded F64 finite "+label,all(math.isfinite(v) for v in struct.unpack("<"+"d"*n,b)))
            decoded_arrays+=1
        for k,v in x.items():visit(v,label+"/"+k)
    elif isinstance(x,list):
        for i,v in enumerate(x):visit(v,label+"/"+str(i))
manifest=[]
for p in sorted(RUN.rglob("*")):
    if not p.is_file():continue
    rel=p.relative_to(RUN).as_posix(); b=p.read_bytes()
    manifest.append({"path":rel,"bytes":len(b),"sha256":sha(b),"git_identity":hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()})
    if p.suffix==".json":visit(json.loads(b),rel)
for p in r["packet_files"]:
    b=(RUN/p["path"]).read_bytes()
    check("packet file bytes "+p["path"],len(b)==p["bytes"] and sha(b)==p["sha256"])
    packet_bytes+=len(b); encoded+=p["encoded_F64_elements"]
check("packet JSON total",packet_bytes==r["packet_JSON_bytes"]==43240)
check("encoded F64 count",encoded==r["logical_encoded_F64_elements"]==486)
check("result count and bytes",len(manifest)==89 and sum(x["bytes"] for x in manifest)==516142)
report={"schema":"pft.functional-kl-distributed.root-original-record-review.v1","checks":checks,"all_checks_passed":all(x["passed"] for x in checks),"check_count":len(checks),"original_files":len(manifest),"original_bytes":sum(x["bytes"] for x in manifest),"decoded_JSON_array_records":decoded_arrays,"NPZ_arrays_opened":0,"new_solver_or_model_calls":0,"source_imports":0,"scope":"Byte, structured-record, original-gate and scalar-arithmetic review of the one previously registered run; not an independent optimizer rerun or interval proof.","retained_results":{"objective_error":cmp["objective_error"],"Q_distance":cmp["Q_distance"],"path_probability":f["path_probability_F64"],"original_protection_max":f["original_protection_max"],"stationarity_norm":f["original_Q_inverse_stationarity_norm"],"ordinary_F64_gap":f["ordinary_F64_duality_gap"]}}
(OUT/"ROOT_ORIGINAL_RECORD_REVIEW.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
(OUT/"ORIGINAL_FILE_MANIFEST.json").write_text(json.dumps({"files":manifest,"complete_original_run":True,"source_commit":r["source_commit"]},indent=2)+"\n")
print(json.dumps({k:v for k,v in report.items() if k!="checks"}))
if not report["all_checks_passed"]:raise SystemExit(1)
