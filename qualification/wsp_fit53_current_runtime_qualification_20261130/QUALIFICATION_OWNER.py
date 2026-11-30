import hashlib,json,os,resource,signal,sys,time,traceback
from pathlib import Path
started=time.monotonic();os.umask(0o077);signal.signal(signal.SIGCHLD,signal.SIG_DFL)
resource.setrlimit(resource.RLIMIT_CPU,(20,22));resource.setrlimit(resource.RLIMIT_AS,(2<<30,2<<30));resource.setrlimit(resource.RLIMIT_FSIZE,(32<<20,32<<20))
raw=Path(sys.argv[1]).read_bytes();assert hashlib.sha256(raw).hexdigest()==sys.argv[2]
r=json.loads(raw);assert r["schema"]=="hepta-fit53-runtime-capsule-owned-request-v1"
source=Path(r["source_root"]);praw=(source/"PROTOCOL.json").read_bytes();assert hashlib.sha256(praw).hexdigest()==r["protocol_sha256"]
p=json.loads(praw);assert p["status"]=="DRAFT" and p["qualified_runtime_capsule"] is None
for name,pin in dict(p["source_files"],**{"qualify_capsule.py":p["read_only_probe"]["source"]}).items():
 path=source/name;body=path.read_bytes();assert not path.is_symlink() and dict(bytes=len(body),sha256=hashlib.sha256(body).hexdigest())==pin
assert p["source_files"]["owned_process.py"]["sha256"]=="9bc0f7b69d57c948f9a05f4b87b1303016ec5897c9cfee61a377b69b664ba214"
sys.path.insert(0,str(source));import owned_process
assert Path(owned_process.__file__).resolve()==(source/"owned_process.py").resolve()
out=Path(r["output"])
argv=[sys.executable,"-B",str(source/"qualify_capsule.py"),str(source/"PROTOCOL.json"),r["protocol_sha256"],r["reader"],str(out/"metadata")]
process=owned_process.supervise(argv,out,r["child_wall_seconds"],child_cpu=(r["child_cpu_soft"],r["child_cpu_hard"]),cleanup_seconds=r["cleanup_seconds"])
result=dict(schema="hepta-fit53-runtime-capsule-owned-result-v1",status="FAILED",request_sha256=sys.argv[2],protocol_sha256=r["protocol_sha256"],process=process,metadata_result=None,capsule_commitment=None,error=None)
if process["cleanup_certain"]:
 try:
  body=(out/"metadata"/"RESULT.json").read_bytes();assert len(body)<=1<<20
  result["metadata_result"]=dict(bytes=len(body),sha256=hashlib.sha256(body).hexdigest())
  q=json.loads(body);result["metadata_status"]=q["status"];result["source_work"]=q["source_work"]
  result["capsule_commitment"]=q.get("capsule_commitment")
  zero=all(q[k]==0 for k in ("model_calls","hidden_forwards","readouts","DP_calls","solver_calls","compress_calls","input_objects_read","entropy_calls"))
  if q["status"]=="COMPLETE":
   assert zero and q["capsules_attempted"]==q["capsules_completed"]==1 and not any(q["source_work"].values())
   assert q["original_work_before"]==q["original_work_after"]==q["source_work"]
   assert q["protocol_sha256"]==r["protocol_sha256"]
   if process["child_exit_code"]==0 and not process["unexpected_descendants"] and not process["timed_out"]:result["status"]="COMPLETE"
 except BaseException:result["error"]=traceback.format_exc()
else:result["status"]="UNKNOWN_CLEANUP"
result["owner_cpu_prefix_seconds"]=time.process_time()
result["whole_cpu_prefix_seconds"]=(result["owner_cpu_prefix_seconds"]+process["scientific_cpu_seconds"])if process["scientific_cost_complete"]else None
result["whole_wall_prefix_seconds"]=time.monotonic()-started
result["unmeasured_tail"]="Final owner receipt write/fsync, print and interpreter exit; external wait records full owner plus reaped child CPU."
result["scope"]="One read-only runtime capsule; zero scientific input decode/model/readout/DP/solver/compression."
if result["status"]=="COMPLETE" and (result["whole_cpu_prefix_seconds"]>r["whole_cpu_seconds"]or result["whole_wall_prefix_seconds"]>r["whole_wall_seconds"]):result["status"]="FAILED_BUDGET"
owned_process.write(out/"OWNED_FINAL.json",result)
print(json.dumps(result,sort_keys=True),flush=True)
raise SystemExit(0 if result["status"]=="COMPLETE"else 1)
