"""One saved-byte/JSON review of a completed failed run. No producer imports."""
import hashlib
import json
import os
from pathlib import Path
import resource
from decimal import Decimal

ROOT = Path("/home/agent/hepta-research-9712401570d1/runtime_weight_held_live152_actions_actual_v2_run53226904043")
CHECKS = []
def check(name, condition, observed=None):
    CHECKS.append({"name": name, "passed": condition is True, "observed": observed})
def raw(path):
    return (ROOT / path).read_bytes()
def obj(path):
    return json.loads(raw(path), parse_float=str)
def sha(data):
    return hashlib.sha256(data).hexdigest()
def write_new(path, data):
    fd=os.open(path, os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW, 0o600)
    try:
        off=0
        while off<len(data):
            n=os.write(fd,data[off:])
            if n<=0: raise RuntimeError("SHORT_WRITE")
            off+=n
        os.fsync(fd)
    finally: os.close(fd)

resource.setrlimit(resource.RLIMIT_CPU,(10,15))
resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
commit="6c574fbfc553b21b01690b4d43226b1b79084a65"
run=json.loads(obj("metadata/RUN_TERMINAL.json")["structuredContent"]["content"])
jobs=obj("metadata/JOBS_TERMINAL.json")["structuredContent"]["jobs"]
arts=obj("metadata/ARTIFACTS_TERMINAL.json")["structuredContent"]["artifacts"]
custody=obj("ARTIFACT_BYTE_CUSTODY_V1.json")
check("run_identity",run["id"]==53226904043 and run["head_sha"]==commit and run["event"]=="push" and run["run_attempt"]==1)
check("run_known_failure",run["status"]=="completed" and run["conclusion"]=="failure")
check("one_job_identity",len(jobs)==1 and jobs[0]["id"]==164830565355 and jobs[0]["run_id"]==run["id"])
check("job_known_failure",jobs[0]["status"]=="completed" and jobs[0]["conclusion"]=="failure")
steps={s["name"]:s for s in jobs[0]["steps"]}
for name in ["Sparse checkout new held152 and unchanged exact supplier closure","Set up fixed official CPython 3.13.18","Seal known-terminal byte custody without importing model or supplier","Retain complete known-terminal scientific archive and source evidence","Retain shell exit and all available early-failure evidence"]:
    check("step_success:"+name,steps[name]["status"]=="completed" and steps[name]["conclusion"]=="success")
check("entry_step_failure",steps["Supply exact environment then run one owned live held152 acceptance"]["conclusion"]=="failure")
check("two_original_artifacts",len(arts)==2 and {x["id"] for x in arts}=={18436496767,18436253696})
for a in arts:
    check("artifact_binding:"+str(a["id"]),a["workflow_run"]["id"]==run["id"] and a["workflow_run"]["head_sha"]==commit and a["expired"] is False)
    c=next(x for x in custody["artifacts"] if x["id"]==a["id"])
    check("download_identity:"+str(a["id"]),c["bytes"]==a["size_in_bytes"] and c["sha256"]==a["digest"].removeprefix("sha256:") and c["all_CRC_and_readbacks_passed"] is True)
    for f in c["members"]:
        data=raw(f["path"])
        check("member_readback:"+f["archive_member"],len(data)==f["bytes"] and sha(data)==f["sha256"])
main="original/pft971240-live-held152-v2-53226904043/"
launch="original/pft971240-live-held152-launcher-v2-53226904043/"
lr=launch+"pft971240-runtime-held-live152-actions-v2-launcher-53226904043/"
rr=raw(main+"artifacts/RUN_RECEIPT.json")
r=json.loads(rr,parse_float=str)
seal_raw=raw(main+"delivery/DELIVERY_SEAL.json")
seal=json.loads(seal_raw,parse_float=str)
check("receipt_exact_identity",len(rr)==2422 and sha(rr)=="544ef6dee3f08d02468448f2ff8a5870255188d8dcae2de2713b204a664c6536")
check("file_equals_shell_stdout",rr==raw(lr+"entry.stdout"))
check("shell_exit_one",raw(lr+"entry.exit")==b"1\n")
check("shell_stderr_empty",raw(lr+"entry.stderr")==b"")
check("duplicate_seal_exact",seal_raw==raw(launch+"pft971240-runtime-held-live152-actions-v2-53226904043/delivery/DELIVERY_SEAL.json"))
check("receipt_known_failed_prefix",r["schema"]=="pft.held152-actions.v2" and r["status"]=="failed_retained_prefix" and r["completed"] is False and r["terminal_unknown"] is False)
check("scientific_not_entered",r["scientific_completed"] is False and r["scientific_gates_passed"] is None and r["phases"]==[] and r["model_owner_phase_requested"] is False)
check("permission_deployment_not_entered",r["interpreter_deployment"]=={})
check("admission_read_rejected_before_io",r["io"]=={})
check("no_old_rerun",r["retries"]==0 and r["old_UNKNOWN_replayed"] is False and r["old_scientific_main_called"] is False)
check("one_exact_error",len(r["errors"])==1 and r["errors"][0]["type"]=="RuntimeError" and r["errors"][0]["message"]=="CANONICAL_FILE")
trace=r["errors"][0]["traceback"]
check("failure_source_lines", "actions_live152_once.py\", line 207" in trace and "acceptance_common.py\", line 51" in trace and "raw = read_exact(Path(args.admission)" in trace)
check("unreached_source_and_inventory_fields",r["source_unchanged"] is False and r["inventory_complete"] is False)
check("seal_known_prefix_only",seal["complete"] is True and seal["model_completed"] is False and seal["raw_model_archive_complete"] is False and seal["terminal_unknown"] is False and seal["errors"]==[])
check("seal_receipt_binding",seal["receipt"]=={"bytes":len(rr),"sha256":sha(rr)} and seal["shell_exit"]==1 and seal["upload_artifacts"] is True)
check("seal_artifact_inventory",seal["artifact_inventory"]["bytes"]==len(rr) and len(seal["artifact_inventory"]["files"])==1 and seal["artifact_inventory"]["files"][0]["path"]=="RUN_RECEIPT.json")
check("seal_launcher_inventory",seal["launcher_inventory"]["bytes"]==2424 and len(seal["launcher_inventory"]["files"])==3 and seal["raw_bytes_before_seal"]==4846)
workflow=raw("launch/WORKFLOW_ACTUAL.yml")
ad=raw("launch/MODEL_ACTIONS_ADMISSION_V2.json")
check("actual_workflow_pin",len(workflow)==5057 and sha(workflow)=="603034b24ee7d1a89a4587653e82544f924178b461657edd889234def4c7ac51")
check("actual_admission_pin",len(ad)==2923 and sha(ad)=="5fe00e4e087c105b229f6f57b92f4a1edcd956a84078bc3b8f1b937709d7bf6c")
check("actual_relative_admission_argument",b'--admission "$PACKAGE/MODEL_ACTIONS_ADMISSION_V2.json"' in workflow and b"PACKAGE: research/pft_stable_transport_20261230_9712/runtime_weight_held_live152_actions_v2" in workflow)
entry=raw("source_evidence/actions_live152_once.py")
common=raw("source_evidence/acceptance_common.py")
check("entry_exact_source",len(entry)==25865 and sha(entry)=="8a9171218d42e9af6d0496903758727eb6eebdfafdcf8028cc851300f6823fed")
check("common_exact_source",len(common)==6449 and sha(common)=="bd9a2c8184394bd408d449aedb3f6ebfe49c25fda6e2cf8376663d141abb1543")
check("caller_does_not_resolve_admission",b"raw = read_exact(Path(args.admission), cap=65536" in entry)
check("strict_absolute_first_predicate",b'p.is_absolute() and p.resolve(strict=True) == p, "CANONICAL_FILE"' in common)
log=raw("logs/JOB_LOG_COMPLETE.txt")
check("complete_log_pin",len(log)==35156 and sha(log)=="7656d015eceffdb2050bd28c82d2a5e956d6baebde1482dc24f3cd7ce81a4653")
payloads=[]
for line in log.decode("utf-8").splitlines():
    i=line.find('{"')
    if i>=0:
        try:
            q=json.loads(line[i:])
            if q.get("schema")=="pft.held152-actions.v2":
                payloads.append((line[i:]+"\n").encode("utf-8"))
        except (ValueError,AttributeError):
            pass
check("one_complete_log_receipt",payloads==[rr])
cost=r["actions_owner_prefix"]
check("CPU_is_cumulative_getrusage",b"ru = resource.getrusage(resource.RUSAGE_SELF)" in entry and b'"user_seconds":ru.ru_utime,"system_seconds":ru.ru_stime' in entry)
result={"schema":"pft.held152-failed-run-saved-byte-review.v1","status":"PASS" if all(x["passed"] for x in CHECKS) else "FAIL","checks":CHECKS,"check_count":len(CHECKS),"failed":[x["name"] for x in CHECKS if not x["passed"]],
"actual":{"run":run["id"],"job":jobs[0]["id"],"commit":commit,"terminal":"completed failure","entry_exit":1,"failure":"CANONICAL_FILE at first relative --admission read","supply_phases":0,"model_owner_requested":False,"model_forwards":0,"helper_processes":0,"permission_normalizer_called":False,"setup_python_action_completed":True,"setup_downloads_CPU_RSS":None},
"cost":{"entry_main_wall_prefix_seconds":cost["wall_seconds"],"process_cumulative_user_seconds":cost["user_seconds"],"process_cumulative_system_seconds":cost["system_seconds"],"process_cumulative_CPU_seconds":str(Decimal(cost["user_seconds"])+Decimal(cost["system_seconds"])),"peak_rss_kib":cost["peak_rss_kib"],"scope_correction":"Original receipt bool says excludes_imports. Source getrusage CPU is cumulative since process start and therefore includes imports; only main wall prefix excludes imports. Final writes and setup action are outside these reported readings. Raw receipt remains unchanged."},
"scope":{"product_imports":0,"controls":0,"model":0,"HIA":0,"new_network":0,"old_tasks_replayed":0,"byte_JSON_hash_review_only":True}}
encoded=(json.dumps(result,sort_keys=True,indent=2)+"\n").encode()
write_new(ROOT/"SAVED_BYTES_REVIEW_V1.json",encoded)
print(json.dumps({"status":result["status"],"checks":len(CHECKS),"failed":result["failed"],"bytes":len(encoded),"sha256":sha(encoded),"actual":result["actual"],"cost":result["cost"]},sort_keys=True))
raise SystemExit(0 if result["status"]=="PASS" else 1)
