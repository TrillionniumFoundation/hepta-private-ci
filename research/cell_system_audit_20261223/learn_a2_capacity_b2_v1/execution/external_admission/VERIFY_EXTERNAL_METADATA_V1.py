"""Root metadata admission for one already terminal B2 capacity run; never executes models."""
import hashlib,json,os,pathlib,stat,time
HERE=pathlib.Path(__file__).resolve().parent
E=pathlib.Path("/home/alex/work/cell-fcf2-learn-a2-capacity-b2-validation-20261223-v1")
C=E/"capacity-qualification-b2"
JOB="1a2a6328db9-d253-17ed4"
DIGEST="0865cc033aa6949d5270cae3c787bd231c3e867dbf4e57cf39ab111fe34c8a44"
BINARY="616fe5a91a02414d93540da1113477342f711ef411d4862b9f2cfd6779dde8ac"
SOURCE="636b7b3f36ac77abe2d48b1f4a29308dc2fdca12fc874599d8e87b68301089f1"
NAMES=("old_reject","cap_minus","cap_exact","cap_plus","actual_train","actual_owned")
def require(ok,why):
    if not ok: raise ValueError(why)
def pairs(items):
    result={}
    for key,value in items:
        require(key not in result,"duplicate JSON key")
        result[key]=value
    return result
def bad_constant(value):
    raise ValueError("nonfinite JSON: "+value)
def parse(raw):
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=bad_constant)
def read(path,limit=1048576):
    p=pathlib.Path(path)
    require(p.is_absolute() and ".." not in p.parts and all(not x.is_symlink() for x in (p,*p.parents)),"original path")
    with p.open("rb") as f:
        a=os.fstat(f.fileno())
        require(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and 0<=a.st_size<=limit,"bounded original file")
        raw=f.read(limit+1);b=os.fstat(f.fileno())
    require(len(raw)==a.st_size and all(getattr(a,k)==getattr(b,k) for k in ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns")),"stable original read")
    return raw
def pin(path,raw):
    return {"path":str(path),"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
records={}
def checked(p):
    raw=read(p["path"])
    require(pin(p["path"],raw)==p,"exact original SHA/bytes")
    records[p["path"]]={"original_pin":p,"raw_utf8":raw.decode()}
    return raw
def loadpath(path):
    return parse(records[str(path)]["raw_utf8"])
request=parse(read(HERE/"ADMISSION_REQUEST.json"))
for p in request["pins"]: checked(p)
def owned(name):
    path=HERE/name;raw=read(path)
    records[str(path)]={"original_pin":pin(path,raw),"raw_utf8":raw.decode()}
    return parse(raw)
launch=owned("H_LAUNCH_ORIGINAL.json")
terminal=owned("H_TERMINAL_ORIGINAL.json")
requested=owned("ROOT_H_REQUEST_ARGUMENTS.json")
build_h=owned("BUILD_H_TERMINAL_ORIGINAL.json")
h=loadpath("/home/alex/.local/state/hepta-runtime-mac-worker/jobs/"+JOB+"/request.json")
require(launch["audit_recorded"] is True and launch["reused"] is False and launch["job"]["id"]==JOB and launch["job"]["request_digest"]==DIGEST,"original launch")
require(launch["job"]["idempotency_key"]=="cell-fcf2-a2-b2-capacity-six-cli-20261223-v1","original stable key")
require(terminal["job_id"]==h["job_id"]==JOB and terminal["launch_nonce"]==h["launch_nonce"] and h["request_digest"]==DIGEST,"original terminal/request owner")
for state in (terminal,build_h):
    require(state["state"]=="succeeded" and type(state["exit_code"]) is int and state["exit_code"]==0 and state["cancelled"] is False and state["timed_out"] is False and state["automatic_retry"] is False,"authoritative success, no retry")
    require(state["output_complete"] is True and state["output_durable"] is True and state["terminal_publication_confirmed"] is True,"durable terminal")
require(build_h["job_id"]=="1a2a6298a8b-d253-17dca","original build owner")
for key in ("executable","args","cwd","env","timeout_seconds","memory_max_bytes","cpu_quota_percent","nice"):
    require(h[key]==requested[key],"actual request "+key)
require(h["timeout_seconds"]==240 and h["memory_max_bytes"]==2147483648 and h["cpu_quota_percent"]==100 and h["nice"]==15,"outer resource contract")
W=loadpath(E/"CAPACITY_QUALIFICATION_WRAPPER_RESULT_B2.json")
R=loadpath(C/"RESULT.json")
T=loadpath(C/"TERMINAL_DEADLINE_GATE.json")
O=loadpath(E/"CAPACITY_OBSERVED_INTERVAL_B2.json")
I=loadpath(E/"CAPACITY_QUALIFICATION_INPUT_B2.json")
G=loadpath(E/"ROOT_CAPACITY_QUALIFICATION_GO_B2.json")
B=loadpath(E/"BUILD_RESULT_B2.json")
P=loadpath(C/"python-capacity/RESULT.json")
for value in (W,R,T,O): require(value["status"]=="PASS","all four inner/outer status gates")
require(W["error"] is None and W["original_child"]==loadpath(E/"CAPACITY_QUALIFICATION_B2.command.json") and W["original_child"]["returncode"]==0,"original child receipt")
require(W["original_result"]==R and W["original_terminal_deadline_gate"]==T and loadpath(C/"RUN_BEGIN.json")==I,"same original nested records")
require(W["source_lineage"]==R["source_lineage"]==loadpath(C/"SOURCE_LINEAGE_BEFORE.json")==loadpath(C/"SOURCE_LINEAGE_AFTER.json"),"same source lineage")
require(W["source_before"]==W["source_after"]==B["source_before"]==B["source_after"] and W["source_before"]["tracked_modified"]==0,"unaltered actual source scope")
require(W["source_manifest_sha256"]==I["source_manifest_sha256"]==G["source_manifest_sha256"]==B["source_manifest_sha256"]==SOURCE,"exact source")
require(W["binary_sha256"]==I["binary"]["sha256"]==G["binary_sha256"]==B["binary"]["sha256"]==BINARY,"actual new binary")
require({k:B["binary"][k] for k in ("path","bytes","sha256")}==I["binary"] and I["binary"]["bytes"]==73264664,"actual binary path/bytes")
require(B["status"]=="SUCCEEDED" and B["returncode"]==0 and B["cargo_build_attempts"]==1 and B["automatic_retry"] is False,"original build")
require(B["product_head"]==G["product_head"]=="555b6055d7ff17abf1e503821dd95f9839213511","fixed product")
for key in ("core_manifest_sha256","qualification_manifest_sha256"):
    require(W[key]==I[key]==G[key],"qualification source "+key)
require(W["build_result_sha256"]==G["build_result_sha256"]==I["build_result"]["sha256"]==records[str(E/"BUILD_RESULT_B2.json")]["original_pin"]["sha256"],"original build pin")
require(W["root_go"]==I["root_go"]==records[str(E/"ROOT_CAPACITY_QUALIFICATION_GO_B2.json")]["original_pin"],"actual exact GO")
require(h["args"]==["-B","/home/alex/work/cell-fcf2-learn-a4-b2-capacity-qualification-static-20261223-v1/wrapper_capacity.py","--go-sha256",I["root_go"]["sha256"]],"original wrapper argv")
s,d=I["original_started_ns"],I["original_deadline_ns"]
timeline=[s,R["actual_end_ns"],T["after_result_write_ns"],W["wrapper_after_all_verification_ns"],O["actual_monotonic_end_ns"],d]
require(all(type(x) is int for x in timeline) and all(a<=b for a,b in zip(timeline,timeline[1:])) and timeline[-2]<d and d-s==180000000000,"one exact original180s")
require(R["original_started_ns"]==T["original_started_ns"]==O["original_monotonic_start_ns"]==s and R["original_deadline_ns"]==T["original_deadline_ns"]==d,"same original clock interval")
require(O["observed_elapsed_ns"]==timeline[-2]-s and O["within_original_deadline_after_result"] is True and O["full_historical_total_active_ns"] is None,"observed interval without invented history")
require(T["reader_reexecutions"]==W["model_reexecution_by_wrapper"]==W["automatic_retries"]==R["automatic_retries"]==0,"no repeated work")
expected={"actual_a2_child_attempts":6,"actual_successful_invocations":2,"actual_expected_refusals":4,"actual_reader_calls":17,"actual_native_calls":0,"unknown_reader_upper":0,"official_data_rows":0,"production_study_executions":0}
require(all(type(R[k]) is int and R[k]==v for k,v in expected.items()) and R["active_or_unknown_process"] is None and R["unverified_phase"] is None and R["qualification_only"] is True,"actual fixed finite counts")
limits=R["actual_cgroup_limits"]
require(limits==W["actual_cgroup_limits"] and JOB in limits["cgroup"] and limits["memory_max_bytes"]==2147483648 and limits["cpu_max"]==[100000,100000] and limits["rlimit_fsize_changed"] is False,"actual bounded original cgroup")
require(limits["rlimit_fsize"][0]==-1 or limits["rlimit_fsize"][0]>=536870913,"inherited FSIZE")
require(len(R["calls"])==6,"six original calls")
last=s;reader=0;call_pins=[]
for n,row in zip(NAMES,R["calls"],strict=True):
    begin,process=row["begin"],row["process"]
    require(row==loadpath(C/(n+".CHECK.json")) and begin==loadpath(C/(n+".BEGIN.json")) and process==loadpath(C/(n+".PROCESS.json")),"actual case originals "+n)
    input_path=C/"inputs"/(n+".json");inp=loadpath(input_path)
    require(begin["input"]==records[str(input_path)]["original_pin"] and begin["name"]==n and begin["attempt"]==process["attempt"]==1 and process["timed_out"] is False,"one exact case")
    require(last<=begin["started_ns"]<=process["ended_ns"]<d and begin["original_deadline_ns"]==d,"ordered same-deadline cases")
    last=process["ended_ns"];clock=inp["clock"]
    require(clock["deadline_monotonic_ns"]==d and O["clock_id"]=="CLOCK_MONOTONIC|"+clock["boot_id"]+"|"+clock["time_namespace"],"same actual boot/time namespace")
    require(process["command"]==[begin["binary"]["path"],"--input",begin["input"]["path"],"--input-sha256",begin["input"]["sha256"]],"same actual binary command")
    require(begin["binary"]["sha256"]==("f447a5078ee05e42913efdf10d8a500a5528b035a84e3c5ab8953106eb34bf3e" if n=="old_reject" else BINARY),"old control or actual new executable")
    facts=row["actual_facts"];number=16 if n=="actual_train" else 1 if n=="actual_owned" else 0
    require(facts["reader_calls"]==number and facts["native_calls"]==0 and process["returncode"]==(0 if number else 1),"actual correct case counts")
    reader+=number
    if not number:
        require(facts["original_guard_reason"]==("profile schema" if n in ("cap_minus","cap_exact") else "unit output ceiling exceeded"),"specific original refusal")
    else:
        orig=loadpath(C/"units"/"actual_chain"/n/"RESULT.json")
        require(orig["status"]=="SUCCEEDED" and orig["reader_exact_count"]==number and orig["reader_unknown_upper_bound"]==0 and orig["detail"]["scores_q24"]==[8388608]*number,"retained original Reader results")
        require(len(orig["completed_rows"])==number,"complete original per-call index")
        for index,done in enumerate(orig["completed_rows"]):
            p=done["original_record"]
            require(done["index"]==index and pathlib.Path(p["path"]).is_relative_to(C),"contained actual Reader record")
            checked(p);call_pins.append(p)
require(reader==17 and len(call_pins)==17,"seventeen original checked Reader records")
require(P["status"]=="PASS" and P["case_count"]==6 and P["actual_function_calls"]=={"runtime_measure.retained":4,"cost_ledger.audit":7} and P["returned"]==9 and P["expected_raised"]==2 and P["unknown"]==0,"actual Python function roster")
require(P["source_before"]==P["source_after"] and P["Reader_or_native_dispatches"]==P["formal_payload_reads"]==P["old_qualification_reruns"]==0,"same actual five modules, no official/model work")
require(len(P["production_calls"])==11,"eleven actual Python calls")
for index,call in enumerate(P["production_calls"],1):
    require(call["ordinal"]==index,"fixed ordinal")
    for k in ("input","outcome"):
        require(pathlib.Path(call[k]["path"]).is_relative_to(C),"contained Python original")
        checked(call[k])
padding=R["original_sparse_files"]+[x["fixture"] for x in P["cases"] if "fixture" in x]
require(len(padding)==9 and sum(x["logical_bytes"] for x in padding)==3623878659,"nine original sparse files")
for p in padding:
    path=pathlib.Path(p["path"]);st=path.lstat()
    require(path.is_relative_to(C) and not path.is_symlink() and stat.S_ISREG(st.st_mode) and st.st_nlink==1,"original sparse regular file")
    require(st.st_size==p["logical_bytes"] and st.st_blocks==p["allocated_blocks_512"] and st.st_ino==p["inode"] and st.st_dev==p["device"] and st.st_ctime_ns==p["ctime_ns"] and st.st_mtime_ns==p["mtime_ns"],"sparse original unchanged")
total=0;entries=0
for parent,dirs,names in os.walk(C,followlinks=False):
    for name in dirs+names:
        p=pathlib.Path(parent)/name;require(not p.is_symlink(),"no retained tree symlink");entries+=1
    for name in names:
        st=(pathlib.Path(parent)/name).lstat()
        require(stat.S_ISREG(st.st_mode) and st.st_nlink==1,"retained regular originals")
        total+=st.st_size
require(total<4294967296 and entries<=131072,"actual retained qualification bound")
main_paths=[E/"CAPACITY_QUALIFICATION_WRAPPER_RESULT_B2.json",C/"RESULT.json",C/"TERMINAL_DEADLINE_GATE.json",E/"CAPACITY_OBSERVED_INTERVAL_B2.json",E/"CAPACITY_QUALIFICATION_INPUT_B2.json",E/"CAPACITY_QUALIFICATION_B2.command.json",E/"ROOT_CAPACITY_QUALIFICATION_GO_B2.json",E/"BUILD_RESULT_B2.json",HERE/"H_LAUNCH_ORIGINAL.json",HERE/"H_TERMINAL_ORIGINAL.json",HERE/"ROOT_H_REQUEST_ARGUMENTS.json",HERE/"BUILD_H_TERMINAL_ORIGINAL.json",pathlib.Path("/home/alex/.local/state/hepta-runtime-mac-worker/jobs/"+JOB+"/request.json")]
receipt={"schema":"hepta.research.b2-capacity-external-admission.v1","status":"ACCEPTED_FOR_FIXED_CAPACITY_DEPENDENCY","formal_study_authorized":False,"host":"pocket4","job_id":JOB,"request_digest":DIGEST,"launch_nonce":h["launch_nonce"],"five_gates":{"H":"PASS","W":"PASS","R":"PASS","T":"PASS","O":"PASS"},"source_manifest_sha256":SOURCE,"binary_sha256":BINARY,"qualification_core_manifest_sha256":W["core_manifest_sha256"],"qualification_manifest_sha256":W["qualification_manifest_sha256"],"wrapper_original_pin":records[str(E/"CAPACITY_QUALIFICATION_WRAPPER_RESULT_B2.json")]["original_pin"],"main_originals":{str(p):records[str(p)] for p in main_paths},"all_checked_original_pins":[x["original_pin"] for x in records.values()],"actual_counts":expected,"python_actual_cases":6,"python_actual_function_calls":P["actual_function_calls"],"five_tested_module_pins":P["source_before"],"original_started_ns":s,"original_deadline_ns":d,"observed_elapsed_ns":O["observed_elapsed_ns"],"clock_id":O["clock_id"],"actual_cgroup_limits":limits,"retained_logical_bytes_observed_after_original_completion":total,"retained_entries":entries,"sparse_files_metadata_checked":9,"sparse_payload_reads":0,"new_Reader_native_or_official_calls":0,"exact_original_Reader_receipt_pins":call_pins,"historical_total_active_ns":None,"final_original_observation_write_self_measured":False,"verifier_source":pin(__file__,read(__file__)),"checklist_sha256":"f2cac6c5abd35df0ec2ff6cea8df6d100181b61733f5a2b2aefec6a39ff137e9","scope":"Root trusted metadata admission. Raw h tool observations retain provider provenance; no cryptographic authenticity claim, no new numeric/model test, no cross-host execution qualification."}
raw=(json.dumps(receipt,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
require(len(raw)<1048576,"bounded independent receipt")
out=HERE/"ROOT_B2_CAPACITY_EXTERNAL_ADMISSION_V1.json"
with out.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
fd=os.open(HERE,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
try:os.fsync(fd)
finally:os.close(fd)
print(json.dumps({"receipt":pin(out,raw),"status":receipt["status"],"original_records_checked":len(records),"Reader":17,"new_model_calls":0}),flush=True)
