"""Metadata-only final binding review; no scientific module imports."""
import copy,hashlib,json,os
from pathlib import Path
BASE=Path("/workspace/scratch/ca8ebade3ce1")
V1=BASE/"runtime_compute/joint_mass26_local_transport_source_v1"
V2=BASE/"runtime_compute/joint_mass26_local_transport_source_v2"
OUT=BASE/"root_reviews/joint26_transport_v2"
RUN_SHA="0d433828a63f23c6a485b1b706e55e980c37052814303479eb0b17bed289616d"
CHECKS=[]; ORIGINALS={}
def pin(b): return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def ck(n,v):
    CHECKS.append({"name":n,"pass":bool(v)})
    if not v: raise AssertionError(n)
def read(p):
    b=p.read_bytes(); ORIGINALS[str(p)]=b; return b
def load(p): return json.loads(read(p))
def fullpin(b):
    return {**pin(b),"lines":len(b.splitlines()),"git_blob_sha1":hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()}
f1=load(V1/"SOURCE_FREEZE_V1.json")
fb=read(V2/"SOURCE_FREEZE_V1.json"); f2=json.loads(fb)
ck("freeze_pin",pin(fb)=={"bytes":3147,"sha256":"35b49a20886f55cd7e659f58c658fc7880ac86f00afbc8dd681c4a6ed27c9d58"})
ck("same9_paths",[r["path"] for r in f1["files"]]==[r["path"] for r in f2["files"]])
for a,b in zip(f1["files"],f2["files"]):
    old=read(V1/a["path"]);new=read(V2/b["path"])
    ck("old:"+a["path"],fullpin(old)=={k:a[k] for k in fullpin(old)})
    ck("new:"+b["path"],fullpin(new)=={k:b[k] for k in fullpin(new)})
    if a["path"]=="BUILD_RUN.py":
        token=b"'--freeze-sha256'"
        ck("one_flag",old.count(token)==1)
        ck("only_builder_flag_delta",new==old.replace(token,b"'--source-freeze-sha256'"))
    else: ck("unchanged:"+a["path"],old==new)
ef=copy.deepcopy(f1);ef["files"]=f2["files"];ck("other_freeze_fields",ef==f2)
run1=load(V1/"LOCAL_RUN_V1.json")
rb=read(V2/"LOCAL_RUN_V1.json");run=json.loads(rb)
ck("run_pin",pin(rb)=={"bytes":17472,"sha256":RUN_SHA})
expected=copy.deepcopy(run1);expected["transport_root"]=str(V2)
expected["science_argv"][8]="--source-freeze-sha256"
for row in expected["support_files"]:
    row["path"]=row["path"].replace(str(V1),str(V2));row.update(pin(read(Path(row["path"]))))
ck("exact_run_delta",run==expected)
for name,row in run["source_originals"].items():
    ck("source:"+name,pin(read(Path(run["source_root"])/name))==row)
for name,row in run["transport_files"].items():
    ck("runtime:"+name,pin(read(V2/name))==row)
for row in run["prerequisite_files"]+run["support_files"]:
    ck("support:"+row["path"],pin(read(Path(row["path"])))=={"bytes":row["bytes"],"sha256":row["sha256"]})
for name in ("python_binary","timeout_binary"):
    row=run[name];ck(name,pin(read(Path(row["path"])))=={"bytes":row["bytes"],"sha256":row["sha256"]})
i1=load(V1/"LOCAL_INVOCATION_V1.json")
ib=read(V2/"LOCAL_INVOCATION_V1.json");inv=json.loads(ib)
ck("invocation_pin",pin(ib)=={"bytes":1747,"sha256":"c747759cd6608dd2395b41aa2959fdf9f8d3c8f6de494b1bcefb5859d5c1a198"})
ei=json.loads(json.dumps(i1).replace(str(V1),str(V2)));ei["argv"][10]=RUN_SHA
ei["run"]={"path":str(V2/"LOCAL_RUN_V1.json"),**fullpin(rb)}
ck("exact_invocation_delta",ei==inv)
caps={"cpu_affinity":1,"as_bytes":536870912,"file_bytes":2097152,
      "science_files":120,"science_bytes":25165824,"output_files":128,"output_bytes":33554432,
      "host_text_bytes":131072,"static_source_bytes":2097152,"internal_seconds":45,"tree_seconds":60,"outer_seconds":90}
ck("caps",run["caps"]==caps)
ck("same_request",run["request_id"]=="ndu-joint-mass26-actual-local-ca8ebade3ce1-v1")
ck("science_flag",run["science_argv"][8]=="--source-freeze-sha256")
ck("science_freeze",run["science_argv"][9]=="376d4c9f337ced6e75d0b82d4acb05a67dec6e462f6c2e0c63669f6ae29160cc")
ap=V2/"LOCAL_EXECUTION_AUTHORIZATION_V1.json"
for n,p in [("actual",Path(run["actual_root"])),("host",Path(run["host_log_root"])),("auth",ap)]:
    ck("unused:"+n,not p.exists() and not p.is_symlink())
prior=BASE/"root_reviews/joint26_transport_v1/ROOT_TRANSPORT_REVIEW_V1.json"
ck("prior_review",pin(read(prior))=={"bytes":2680,"sha256":"27b6a81a08e03496bc5f057070f3e7f307bc421ec01935c8255d41b55853e6a1"})
for p,b in ORIGINALS.items():ck("before_after:"+p,Path(p).read_bytes()==b)
def create(p,obj):
    b=(json.dumps(obj,ensure_ascii=False,indent=2)+"\n").encode()
    with p.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
    if p.read_bytes()!=b:raise AssertionError("created readback")
    return pin(b)
OUT.mkdir(parents=True,exist_ok=True)
report={"schema":"hepta.joint26.root-final-transport-review.v2","status":"PASS_CONCRETE_LOCAL_EXECUTION",
 "reviewer":"root","run":pin(rb),"transport_freeze":pin(fb),
 "closed_revision":"R1 builder flag equals the exact science parser and driver flag",
 "prior_review":{"path":str(prior),**pin(ORIGINALS[str(prior)])},"checks":CHECKS,"checks_count":len(CHECKS),
 "originals":[{"path":p,**pin(b)} for p,b in sorted(ORIGINALS.items())],
 "scope":"One fixed26 candidate+8 reference qualification in the existing unused namespace",
 "scientific_calls":0,"new_AST_calls":0,"six_runtime_sources_unchanged":True,
 "science_sources_unchanged":True,"installed_environment_not_counted_as_copied_task_artifacts":True,
 "actual_exit_and_full_readback_required":True,"aggregate_memory_and_physical_cost_proved":False}
rp=create(OUT/"ROOT_FINAL_TRANSPORT_REVIEW_V2.json",report)
auth={"schema":"hepta.joint26.local-execution-authorization.v1","authorized":True,
 "request_id":run["request_id"],"run":pin(rb),"caps":caps,"maximum_scientific_executions":1,
 "review":{"path":str(OUT/"ROOT_FINAL_TRANSPORT_REVIEW_V2.json"),**rp},
 "execution_route":"local_executor","candidate_calls":26,"reference_calls":8,"models":0,"native":0,
 "network_calls":0,"old_unknown_requests_authorized":False,"automatic_retries":0,
 "require_authoritative_exit_ECHILD_all_originals_and_host_streams":True}
authpin=create(ap,auth)
print(json.dumps({"status":report["status"],"review":rp,"authorization":{"path":str(ap),**authpin},
 "metadata_checks":len(CHECKS),"candidate":0,"reference":0}))
