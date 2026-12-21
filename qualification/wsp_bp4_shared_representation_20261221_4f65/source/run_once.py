"""One create-only scientific claim; parent observes actual child terminal and cost."""
import hashlib, json, os, sys, time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from value_io import need, checked_file, canonical
from contract import KEY, STATUS, validate_protocol
THREAD_ENV=('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS','PYTHONNOUSERSITE')
from parent_control import launch
from terminal_contract import validate_terminals
from durability import sync_directory

def durable(path,value):
 raw=canonical(value)+b"\n"
 with Path(path).open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
 sync_directory(Path(path).parent)
 return {"path":str(path),"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def prefix_state(root):
 events=root/"worker"/"EVENTS.jsonl";confirmed=None;intent=None;last=None;rows=0
 if events.exists():
  try:raw=events.read_bytes()
  except OSError as e:return {"read_error":repr(e),"partial_unconfirmed_calls_claimed_zero":False}
  for line in raw.splitlines():
   try:e=json.loads(line)
   except (ValueError,UnicodeDecodeError):break
   if type(e) is not dict:break
   rows+=1;last=e
   if str(e.get("kind", "")).endswith("_BEGIN"):intent=e
   if str(e.get("kind", "")).endswith("_COMPLETE"):confirmed=e
 return {"complete_event_lines":rows,"last_complete_event":last,"last_operation_intent":intent,
         "last_completed_operation":confirmed,"partial_unconfirmed_calls_claimed_zero":False}
def main():
 c0=time.process_time();w0=time.monotonic()
 path=Path(sys.argv[1]).resolve();pin={"path":str(path),"bytes":int(sys.argv[2]),"sha256":sys.argv[3]}
 p=json.loads(checked_file(pin));validate_protocol(p)
 need(p["source_pins"]["run_once.py"]["path"]==str(Path(__file__).resolve()),"this pinned parent")
 checked_file(p["Python_binary"])
 for item in p["source_pins"].values():checked_file(item)
 for item in p["all_input_pins"]:checked_file(item)
 for item in p["control_dependency_pins"]:checked_file(item)
 root=Path(p["execution_root"])
 need(root.is_absolute() and not root.exists() and not root.is_symlink(),"unused unique execution directory")
 need(Path(p["scientific_output_root"])==root/"worker","fixed worker output")
 need(p["limits"]["CPU_affinity"]==[8] and 8 in os.sched_getaffinity(0),"declared available CPU")
 space=os.statvfs(root.parent)
 need(space.f_bavail*space.f_frsize>=p["limits"]["child_output_bytes"]+33554432,"evidence capacity plus control reserve")
 root.mkdir(mode=0o700);sync_directory(root.parent);sync_directory(root)
 claim=durable(root/"CLAIM.json",{"scientific_key":KEY,"protocol":pin,"claim_unix_ns":time.time_ns(),
   "maximum_child_executions":1,"automatic_retry":False,"scientific_calls_before_claim":0})
 argv=[p["Python_binary"]["path"],"-B","-I",p["source_pins"]["entry.py"]["path"],str(path),str(pin["bytes"]),pin["sha256"]]
 env={"PATH":"/usr/bin:/bin","LANG":"C.UTF-8","TZ":"UTC",**{k:"1" for k in THREAD_ENV}}
 durable(root/"PARENT_INTENT.json",{"claim":claim,"argv":argv,"environment":env,"limits":p["limits"],
   "working_directory":p["workspace_root"],"process_started_before_intent":False})
 terminal=launch(argv,env,p["workspace_root"],p["limits"],root/"stdout.log",root/"stderr.log")
 entry=None;worker=None;read_errors=[]
 for name in ("ENTRY_RESULT.json","worker/RESULT.json"):
  q=root/name
  if q.exists():
   try:
    need(q.stat().st_size<=p["limits"]["file_bytes"],"bounded terminal read")
    v=json.loads(q.read_bytes());need(type(v) is dict,"terminal must be a mapping")
    if name=="ENTRY_RESULT.json":entry=v
    else:worker=v
   except BaseException as e:read_errors.append({"path":name,"error":repr(e)})
 unchanged=True
 try:
  checked_file(pin)
  for item in p["source_pins"].values():checked_file(item)
  for item in p["all_input_pins"]:checked_file(item)
 except BaseException as e:unchanged=False;read_errors.append({"phase":"postrun_input_binding","error":repr(e)})
 admission=validate_terminals(entry,worker,pin)
 ok=bool(terminal["reaped"] and terminal["exit_code"]==0 and not terminal["timed_out"]
  and not terminal["error"] and admission["passed"] and unchanged and not read_errors)
 records=[]
 for q in sorted(root.rglob("*")):
  try:
   need(not q.is_symlink(),"no output symlink")
   if q.is_file():
    raw=q.read_bytes();records.append({"path":str(q.relative_to(root)),"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()})
  except BaseException as e:ok=False;read_errors.append({"phase":"output_inventory","path":str(q),"error":repr(e)})
 result={"scientific_key":KEY,"protocol":pin,"claim":claim,"scientific_completed":ok,
  "status":STATUS if ok else "FAILED_OR_INCOMPLETE_REPRESENTATION",
  "terminal":terminal,"entry_result_present":entry is not None,"worker_result_present":worker is not None,
  "worker_counts":worker.get("counts") if worker else None,"durable_prefix":prefix_state(root),"terminal_admission":admission,
  "input_source_bytes_unchanged":unchanged,"errors":read_errors,"files_before_parent_result":records,
  "parent_CPU_seconds":time.process_time()-c0,"parent_wall_seconds":time.monotonic()-w0,
  "new_deployment_admission":False,"original_B49_protection_rejections_retained":True,"privileged_diagnostic_only":True,
  "automatic_retry":False,"provider_attestation":False}
 durable(root/"PARENT_RESULT.json",result)
 print(json.dumps({k:result[k] for k in ("status","scientific_completed","parent_CPU_seconds","parent_wall_seconds")}))
 print(json.dumps(terminal));return 0 if ok else 1
if __name__=="__main__":raise SystemExit(main())
