"""One bounded invocation of the fixed saved-data script; no model."""
import hashlib,json,os,pathlib,subprocess,sys,time,traceback
root=pathlib.Path("/home/agent/ndu-r399-recovery/audit/video_local_motion_actual_v1")
run=root/"exact_validation_run_v2";run.mkdir(mode=0o700,exist_ok=False)
script=root/"VALIDATION_EXACT_QUADRATIC.v3.py";archive=root/"VIDEO_COMPLETE.tar.gz"
def pin(p):
 b=p.read_bytes();return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def put(name,obj):
 b=(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
 with (run/name).open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
 assert (run/name).read_bytes()==b
 return pin(run/name)
sp={"bytes":15957,"sha256":"4564f294b7193869b62fe1b971bd0387d9de4d210d2302138675abcdd940f474"}
ap={"bytes":5616691,"sha256":"34e80d88ca1f7d5783397d83cf03fd0acd74df9674c8edc4db027a5a8c4586d9"}
args=[sys.executable,"-I","-B",str(script),str(archive),str(run/"result")]
start={"argv":args,"source_before":pin(script),"archive_before":pin(archive),"wall_seconds":120,"child_AS_bytes":1073741824,"child_CPU_affinity_count":1,"output_cap_bytes":1048576,"model_calls":0}
assert start["source_before"]==sp and start["archive_before"]==ap
put("START.json",start)
began=time.monotonic();actual={"first_error":None,"secondary_errors":[],"timeout":False,"child_exit_code":None,"model_calls":0};out=err=None
try:
 out=(run/"stdout.bin").open("xb");err=(run/"stderr.bin").open("xb")
 p=subprocess.run(args,stdout=out,stderr=err,timeout=120,start_new_session=True,check=False)
 actual["child_exit_code"]=p.returncode
except BaseException as e:
 actual["first_error"]={"type":type(e).__name__,"message":str(e)};actual["timeout"]=isinstance(e,subprocess.TimeoutExpired);actual["traceback"]=traceback.format_exc()
finally:
 for f,label in ((out,"stdout"),(err,"stderr")):
  if f is not None:
   try:f.flush();os.fsync(f.fileno())
   except BaseException as e:
    row={"phase":label+"_fsync","type":type(e).__name__,"message":str(e)}
    if actual["first_error"] is None:actual["first_error"]=row
    else:actual["secondary_errors"].append(row)
   try:f.close()
   except BaseException as e:
    row={"phase":label+"_close","type":type(e).__name__,"message":str(e)}
    if actual["first_error"] is None:actual["first_error"]=row
    else:actual["secondary_errors"].append(row)
actual["seconds"]=time.monotonic()-began
actual["source_after"]=pin(script);actual["archive_after"]=pin(archive)
actual["stdout"]=pin(run/"stdout.bin");actual["stderr"]=pin(run/"stderr.bin")
actual["source_unchanged"]=actual["source_after"]==sp;actual["archive_unchanged"]=actual["archive_after"]==ap
rp=run/"result/RESULT.json";actual["result"]=pin(rp) if rp.exists() else None;actual["status"]=json.loads(rp.read_text()).get("status") if rp.exists() else None
actual["passed"]=actual["child_exit_code"]==0 and actual["status"]=="COMPLETE" and actual["first_error"] is None and not actual["secondary_errors"] and actual["source_unchanged"] and actual["archive_unchanged"]
receipt=put("ACTUAL.json",actual)
print(json.dumps({"actual":actual,"actual_pin":receipt},sort_keys=True),flush=True)
if actual["stderr"]["bytes"]:
 print("ORIGINAL_CHILD_STDERR_BEGIN",flush=True);sys.stdout.write((run/"stderr.bin").read_text());print("ORIGINAL_CHILD_STDERR_END",flush=True)
raise SystemExit(0 if actual["passed"] else 1)
