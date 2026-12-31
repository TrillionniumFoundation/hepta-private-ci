"""Independent original-byte and saved-result readback; no scientific calls."""
import hashlib,json,os
from pathlib import Path
BASE=Path("/workspace/scratch/ca8ebade3ce1")
R=BASE/"runtime_compute"
A=R/"execution/joint_mass26_actual_local_v1"
T=R/"joint_mass26_local_transport_source_v2"
L=R/"joint_mass26_local_launch_record_v1"
E=R/"joint_mass26_local_build_evidence_v2"
OUT=BASE/"root_reviews/joint26_actual_v1"
checks=[]; originals={}
def ck(n,v):
    checks.append({"name":n,"pass":bool(v)})
    if not v:raise AssertionError(n)
def pin(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def raw(p):
    b=p.read_bytes()
    if str(p) in originals:ck("repeat_original:"+str(p),originals[str(p)]==b)
    else:originals[str(p)]=b
    return b
def load(p):return json.loads(raw(p))
rb=raw(T/"LOCAL_RUN_V1.json");run=json.loads(rb)
ck("run_pin",pin(rb)=={"bytes":17472,"sha256":"0d433828a63f23c6a485b1b706e55e980c37052814303479eb0b17bed289616d"})
actual={}
for p in A.rglob("*"):
    ck("unlinked:"+str(p),not p.is_symlink())
    if p.is_file():actual[p.relative_to(A).as_posix()]=pin(raw(p))
expected={"science/"+x for x in run["normal_science_paths"]}|{"science.stdout.log","science.stderr.log","RUN_RECEIPT.json","ARTIFACT_MANIFEST.json"}
ck("exact114",set(actual)==expected and len(actual)==114)
ck("902149_bytes",sum(v["bytes"] for v in actual.values())==902149)
ck("per_file",max(v["bytes"] for v in actual.values())<=2097152)
host={n:pin(raw(L/n)) for n in ("HOST_STDOUT.log","HOST_STDERR.log")}
ck("host590",host["HOST_STDOUT.log"]["bytes"]==590 and host["HOST_STDERR.log"]["bytes"]==0)
hostmsg=json.loads(originals[str(L/"HOST_STDOUT.log")])
ck("host_final",hostmsg["passed_before_final_exit"] is True and hostmsg["complete_tree_quiescent"] is True and hostmsg["primary"] is None and hostmsg["secondary"]==[] and hostmsg["elapsed_seconds"]<82)
tool=load(E/"ACTUAL_TOOL_TERMINAL_V1.json");first=load(E/"ACTUAL_FIRST_EXEC_V1.json")
ck("recorded_authoritative_exit0",tool["exit_code"]==0 and tool["chunk_id"]=="2001d7" and first["session_id"]==60805)
receipt=load(A/"RUN_RECEIPT.json");manifest=load(A/"ARTIFACT_MANIFEST.json")
ck("receipt_original",actual["RUN_RECEIPT.json"]=={"bytes":30068,"sha256":"44f37dfacec157e348b603a493968ed45bebda7389001dcffcd2bc919adc4935"})
ck("no_primary",receipt["primary"] is None and receipt["secondary"]==[] and receipt["passed_before_final_exit"] is True)
sup=receipt["supervision"]
ck("scientific_exit",sup["scientific_exit_code"]==0 and sup["passed"] is True and sup["scientific_timeout"] is False)
ck("ECHILD",sup["complete_tree_quiescent"] is True and sup["cleanup"]["complete"] is True and not sup["leader_left_descendants"] and sup["adopted_descendants"]==[])
ck("supervision_time",sup["scientific_seconds"]==4.334984646000521 and sup["scientific_seconds"]<60)
ck("launch_once",receipt["scientific_launch_attempted"] is True and receipt["scientific_process_created"] is True and receipt["automatic_retries"]==0)
def seal(rows,names,prefix=""):
    ck("seal_names:"+str(len(names)),len(rows)==len(names) and {r["path"] for r in rows}==names)
    for r in rows:ck("seal:"+prefix+r["path"],actual[prefix+r["path"]]=={"bytes":r["bytes"],"sha256":r["sha256"]})
seal(manifest["files_excluding_self"],set(actual)-{"ARTIFACT_MANIFEST.json"})
ck("inclusive_manifest",manifest["files_including_self"]==114 and manifest["bytes_including_self"]==902149)
seal(receipt["files_before_receipt"],set(actual)-{"ARTIFACT_MANIFEST.json","RUN_RECEIPT.json"})
ck("static_admission",receipt["admission"]["inclusive_static_source_bytes"]==376866)
ck("inclusive1279605",902149+590+376866==1279605 and 1279605<=33554432)
for name,row in run["source_originals"].items():
    ck("source:"+name,pin(raw(Path(run["source_root"])/name))==row)
for name,row in run["transport_files"].items():ck("runtime:"+name,pin(raw(T/name))==row)
for row in run["prerequisite_files"]+run["support_files"]:
    ck("support:"+row["path"],pin(raw(Path(row["path"])))=={"bytes":row["bytes"],"sha256":row["sha256"]})
ck("auth",pin(raw(T/"LOCAL_EXECUTION_AUTHORIZATION_V1.json"))==receipt["admission"]["authorization"])
ck("source_before_after",receipt["source_before"]==receipt["source_after"]==run["source_originals"])
ck("runtime_before_after",receipt["transport_before"]==receipt["transport_after"]==run["transport_files"])
ck("resources",receipt["environment"]["affinity"]==[0] and receipt["environment"]["rlimit_as"]==[536870912]*2 and receipt["environment"]["rlimit_fsize"]==[2097152]*2)
q=load(A/"science/QUALIFICATION.json");terminal=load(A/"science/TERMINAL_GATE.json")
ck("Q_pin",actual["science/QUALIFICATION.json"]=={"bytes":49105,"sha256":"e3e274aea33736db497245e52f4c2765d481626eac0596371a757b21c0c36c0f"})
ck("Q_gate",q["passed"] is True and q["status"]=="PASSED_FIXED_26_CASES" and len(q["gates"])==10 and all(v is True for v in q["gates"].values()))
ck("counts",q["candidate_calls_attempted"]==26 and q["reference_calls_attempted"]==8)
ck("work_totals",q["candidate_work_attempts"]==6911 and q["reference_arithmetic_steps"]==4138)
science=set(run["normal_science_paths"])
seal(terminal["files_before_this_record"],science-{"TERMINAL_GATE.json"},"science/")
cs=load(A/"science/CASE_SEAL.json");rs=load(A/"science/REFERENCE_SEAL.json")
cn={"SOURCE_BEFORE.json"}|{p for p in science if p.startswith(("cases/","partial/candidate_"))}
rn={"REFERENCE_MODULE.json"}|{p for p in science if p.startswith(("reference/","partial/reference_"))}
ck("phase_counts",len(cn)==79 and len(rn)==25)
seal(cs["files"],cn,"science/");seal(rs["files"],rn,"science/")
module=load(A/"science/REFERENCE_MODULE.json")
order=[module[k] for k in ("candidate_seal_completed_ns","reference_import_started_ns","reference_import_completed_ns")]
ck("reference_after_seal",order==sorted(order))
sb=load(A/"science/SOURCE_BEFORE.json");sa=load(A/"science/SOURCE_AFTER.json")
ck("source_exact_same",sb["source"]==sa["source"])
bm={m["module"]:m for m in sb["modules"]};am={m["module"]:m for m in sa["modules"]}
ck("original_modules_same",all(am[k]==v for k,v in bm.items()))
ck("only_added_reference",len(am)==len(bm)+1 and [am[k]["path"] for k in am.keys()-bm.keys()]==["qualification_reference/polynomial_reference.py"])
positive=run["positive_ids"];cases=positive+[x[0] for x in run["negative_specs"]]
ck("case_order",[x["id"] for x in q["candidate_cases"]]==cases)
ck("reference_order",[x["id"] for x in q["reference_cases"]]==positive)
totals=("mean","second_moment","variance","mean_direction","second_moment_direction","variance_direction")
observed={};reference={};worksum=0;refsum=0;original_check_count=0
for i,name in enumerate(cases):
    entered=load(A/("science/cases/"+name+"/ENTERED.json"))
    obs=load(A/("science/cases/"+name+"/OBSERVED.json"))
    observed[name]=obs
    fp=pin((json.dumps(entered["input"],sort_keys=True,ensure_ascii=True,allow_nan=False,separators=(",",":"))+"\n").encode("ascii"))
    ck("input_fingerprint:"+name,fp==entered["input_identity"]==obs["input_before"]==obs["input_after"])
    ck("case_primary:"+name,obs["failure"]=={"primary":None,"secondary":[]})
    ck("case_checks:"+name,all(x["passed"] is True for x in obs["semantic_checks"]))
    original_check_count+=len(obs["semantic_checks"])
    work=obs["work"]["fields"];worksum+=work["attempts"]
    kinds=[x["$tuple"] for x in work["by_kind"]["$tuple"]]
    ck("work_sum:"+name,sum(x[1] for x in kinds)==work["attempts"] and len({x[0] for x in kinds})==len(kinds))
    qr=q["candidate_cases"][i]
    ck("case_summary:"+name,qr["passed"] is True and qr["entered"] is True and qr["invocation_attempted"] is True
       and qr["attempts"]==work["attempts"] and qr["completed_branches"]==work["completed_branches"]
       and qr["observed"]=={"path":"cases/"+name+"/OBSERVED.json",**actual["science/cases/"+name+"/OBSERVED.json"]})
    if i<8:
        ck("positive_return:"+name,obs["error"] is None and obs["result"]["$type"]=="joint_mass_sensitivity_v1.contract.SensitivityResult")
        ck("positive_scope:"+name,obs["result"]["fields"]["execution_authority"]=="DENY_ALL"
           and obs["result"]["fields"]["full_host_cost"] is None and obs["result"]["fields"]["physical_calibration"] is None)
    else:
        code=run["negative_specs"][i-8][1]
        ck("expected_rejection:"+name,obs["result"] is None and obs["error"]["message"]==code
           and obs["error"]["type"]==("SensitivityDeadline" if code=="DEADLINE" else "SensitivityError"))
    part=load(A/("science/partial/candidate_"+format(i+1,"02d")+".json"))
    ck("candidate_partial:"+name,part["candidate_calls_attempted"]==i+1 and part["reference_calls_attempted"]==0
       and part["candidate_cases"]==q["candidate_cases"][:i+1] and part["not_entered"]==cases[i+1:])
ck("sum6911",worksum==6911)
for i,name in enumerate(positive):
    ro=load(A/("science/reference/"+name+"/OBSERVED.json"));reference[name]=ro
    ref=ro["reference"];can=observed[name]["result"]["fields"]
    ck("reference_primary:"+name,ro["error"] is None and ro["failure"]=={"primary":None,"secondary":[]})
    ck("reference_checks:"+name,all(x["passed"] is True for x in ro["checks"]));original_check_count+=len(ro["checks"])
    ck("reference_input:"+name,ro["input_after"]==observed[name]["input_before"])
    ck("all_six_totals:"+name,all(can[k]==ref[k] for k in totals))
    cb=can["branches"]["$tuple"];rr=ref["branches"]["$tuple"]
    ck("branch_count:"+name,len(cb)==len(rr))
    for j,(c,r) in enumerate(zip(cb,rr)):
        c=c["fields"]
        ck("branch_exact:"+name+":"+str(j),c["kind"]==r["kind"]
           and all(c[k]==r[k] for k in ("first","second","first_direction","second_direction"))
           and c["mass"]["$tuple"]==[v["$tuple"][0] for v in r["mass_polynomials"]["$tuple"]]
           and c["mass_direction"]["$tuple"]==[v["$tuple"][1] for v in r["mass_polynomials"]["$tuple"]]
           and c["probability"]==r["probability_polynomial"]["$tuple"][0]
           and c["probability_direction"]==r["probability_polynomial"]["$tuple"][1])
    refsum+=ref["arithmetic_steps"]
    qr=q["reference_cases"][i]
    ck("reference_summary:"+name,qr["arithmetic_steps"]==ref["arithmetic_steps"] and qr["passed"] is True
       and qr["observed"]=={"path":"reference/"+name+"/OBSERVED.json",**actual["science/reference/"+name+"/OBSERVED.json"]})
    part=load(A/("science/partial/reference_"+format(i+1,"02d")+".json"))
    ck("reference_partial:"+name,part["reference_calls_attempted"]==i+1 and part["reference_cases"]==q["reference_cases"][:i+1]
       and part["not_entered"]==positive[i+1:])
ck("sum4138",refsum==4138)
def f(n,d=1):return {"$fraction":[format(n,"x"),format(d,"x")]}
def fields(name):return observed[name]["result"]["fields"]
p1=fields(positive[0])
ck("hand_constant",p1["mean"]==f(-1) and p1["variance"]==f(0) and p1["mean_direction"]==f(0))
p2=fields(positive[1]);b2=p2["branches"]["$tuple"][0]["fields"]
ck("hand_nonsymmetric",b2["belief_gradient"]=={"$tuple":[f(-7,2),f(-13,2)]}
   and p2["mean_direction"]==f(-3,4) and p2["variance_direction"]==f(0))
b4=fields(positive[3])["branches"]["$tuple"][0]["fields"]
ck("tiny_positive",b4["probability"]==f(1,1<<63) and b4["kind"]=="POSITIVE_MASS")
b5=fields(positive[4])["branches"]["$tuple"][1]["fields"]
ck("birth_anchor",b5["kind"]=="FIRST_ORDER_SUPPORT_BIRTH" and b5["posterior"] is None
   and b5["birth_posterior"]=={"$tuple":[f(1,4),f(3,4)]}
   and b5["first_direction"]==f(-1,32) and b5["second_direction"]==f(1,512))
b6=fields(positive[5])["branches"]["$tuple"][1]["fields"]
r6=reference[positive[5]]["reference"]["branches"]["$tuple"][1]
ck("second_order_birth",b6["kind"]=="ZERO_FIRST_ORDER_MASS" and b6["posterior"] is None
   and b6["first_direction"]==f(0) and r6["probability_polynomial"]["$tuple"][2]==f(1))
p7=fields(positive[6])
ck("duplicate_sensor_joint",p7["mean"]==f(-5,8) and p7["variance"]==f(9,64)
   and p7["mean_direction"]==f(-3,32) and p7["variance_direction"]==f(0)
   and [x["fields"]["outcome_id"] for x in p7["branches"]["$tuple"]]==["sensor00","sensor11"])
ck("full_work",fields(positive[7])["work"]["fields"]["attempts"]==2321
   and reference[positive[7]]["reference"]["arithmetic_steps"]==2569)
r17=observed[cases[-2]]["work"]["fields"];r18=observed[cases[-1]]["work"]["fields"]
ck("budget_rejection",r17["attempts"]==1501 and r17["completed_branches"]==1 and r17["operation_limit"]==1500)
ck("preexpired",r18["attempts"]==1 and r18["completed_branches"]==0 and r18["expired"] is True)
ck("null_scope",q["execution_authority"]=="DENY_ALL" and q["physical_calibration"] is None and q["full_host_cost"] is None
   and all(type(v) is int and v==0 for v in q["zero_call_scope"].values()))
ck("final_phase",terminal["passed"] is True and q["phase_before_final_output"]["expired"] is False
   and q["phase_before_final_output"]["elapsed_ns"]<45000000000 and terminal["phase"]["elapsed_ns"]<45000000000)
for p,b in originals.items():ck("final_original:"+p,Path(p).read_bytes()==b)
report={"schema":"hepta.joint26.root-actual-readback.v1","status":"PASS_EXACT_FINITE_SYNTHETIC_JOINT_MASS26",
 "request_id":run["request_id"],"reviewer":"root","actual_root":str(A),
 "checks":checks,"checks_count":len(checks),"all_checks_pass":all(x["pass"] for x in checks),
 "original_semantic_checks_read":original_check_count,"candidate_calls_observed":26,"reference_calls_observed":8,
 "work_observed":{"candidate":6911,"reference":4138},"actual_files":114,"host_files":2,
 "artifact_bytes":902149,"host_bytes":590,"static_task_source_bytes":376866,"inclusive_measured_bytes":1279605,
 "qualification":actual["science/QUALIFICATION.json"],"recorded_tool_exit":tool,
 "scientific_exit_code":0,"ECHILD_observed":True,"supervision_seconds":sup["scientific_seconds"],
 "originals":[{"path":p,**pin(b)} for p,b in sorted(originals.items())],
 "root_new_scientific_calls":0,"root_candidate_reference_imports":0,"root_AST_calls":0,
 "root_actions":"Read originals, compare serialized exact results/manual constants, verify metadata and hashes.",
 "scope":{"finite_declared_law_only":True,"full_jacobian":False,"models":0,"HIA":0,"physical_calibration":None,"full_host_cost":None,"aggregate_memory":None}}
OUT.mkdir(parents=True,exist_ok=True)
b=(json.dumps(report,ensure_ascii=False,indent=2)+"\n").encode()
p=OUT/"ROOT_ACTUAL_READBACK_V1.json"
with p.open("xb") as out:out.write(b);out.flush();os.fsync(out.fileno())
assert p.read_bytes()==b
print(json.dumps({"path":str(p),**pin(b),"status":report["status"],"checks":len(checks),"original_semantic_checks":original_check_count}))
