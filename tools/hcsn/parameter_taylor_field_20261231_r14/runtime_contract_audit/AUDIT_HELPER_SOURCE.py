import os,sys,time,signal,resource
START=time.monotonic()
signal.signal(signal.SIGALRM,signal.SIG_DFL)
signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM})
signal.setitimer(signal.ITIMER_REAL,25)
resource.setrlimit(resource.RLIMIT_AS,(128<<20,128<<20))
cpu=min(os.sched_getaffinity(0));os.sched_setaffinity(0,{cpu})
import json,hashlib,difflib,traceback,uuid
from pathlib import Path
ROOT=Path("/home/qian-qi/work/hcsn-audit-3c210f35677b/r14-runtime-contract-audit-20261231-v1")
PAIRS=json.loads("[{\"name\":\"hepta_colab.py\",\"old\":\"/home/qian-qi/.hepta-colab-releases/private-owned-encoder-v1/hepta_colab.py\",\"old_sha256\":\"88cd82b7cf72fe78644b87246a14e0b123224358f9d6f53a560eb3fef0d9a00c\",\"current\":\"/home/qian-qi/.hepta-colab-releases/current-contract-base-282018-v24-r2/hepta_colab.py\",\"current_sha256\":\"491247ea4b3c57d1df63227badc12176eb8567ad290e10d3a829e2b06fe44756\"},{\"name\":\"remote_runner.py\",\"old\":\"/home/qian-qi/.hepta-colab-releases/private-owned-encoder-v1/remote_runner.py\",\"old_sha256\":\"80b94654b31fb659a1468f4ffa634ce31f99f13308275684da6c0ed74fa37171\",\"current\":\"/home/qian-qi/.hepta-colab-releases/current-contract-base-282018-v24-r2/remote_runner.py\",\"current_sha256\":\"2943b41378097ca035410fd9d60b1f8e9b565ab390236b19e0af86ce4fa766b3\"}]")
def sha(b):return hashlib.sha256(b).hexdigest()
def put(p,b):
 with p.open("xb") as f:
  if f.write(b)!=len(b):raise RuntimeError("short write")
  f.flush();os.fsync(f.fileno())
 if p.read_bytes()!=b:raise RuntimeError("readback")
root_parent=ROOT.parent
v=os.statvfs(root_parent)
if v.f_bavail*v.f_frsize < 8<<20:raise RuntimeError("8 MiB capacity required")
ROOT.mkdir()
result={"schema":"hepta.r14.runtime-contract-source-diff.v1","execution_id":str(uuid.uuid4()),
"source_execution":0,"ODE":0,"provider_calls":0,"runtime_changes":0,"rows":[],"accepted":False,
"resources":{"affinity":sorted(os.sched_getaffinity(0)),"rlimit_as":resource.getrlimit(resource.RLIMIT_AS)},
"failure":None}
try:
 for pair in PAIRS:
  row={"name":pair["name"],"status":"started"};result["rows"].append(row)
  old=Path(pair["old"]).read_bytes();new=Path(pair["current"]).read_bytes()
  if sha(old)!=pair["old_sha256"] or sha(new)!=pair["current_sha256"]:raise RuntimeError("source pin")
  d="".join(difflib.unified_diff(old.decode().splitlines(True),new.decode().splitlines(True),
      fromfile="private-owned-encoder-v1/"+pair["name"],tofile="current-contract-base-282018-v24-r2/"+pair["name"]))
  b=d.encode();name=pair["name"]+".diff";put(ROOT/name,b)
  if Path(pair["old"]).read_bytes()!=old or Path(pair["current"]).read_bytes()!=new:raise RuntimeError("source changed")
  row.update(status="completed",old_bytes=len(old),old_sha256=sha(old),current_bytes=len(new),
    current_sha256=sha(new),diff={"name":name,"bytes":len(b),"sha256":sha(b),"lines":len(d.splitlines())})
 result["accepted"]=True
except BaseException as e:
 result["failure"]={"type":type(e).__name__,"message":str(e),"traceback":traceback.format_exc()}
result["elapsed_seconds"]=time.monotonic()-START
result["resources"]["max_rss"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
raw=(json.dumps(result,sort_keys=True,indent=2)+"\n").encode();put(ROOT/"RESULT.json",raw)
print(json.dumps({"path":str(ROOT),"accepted":result["accepted"],"bytes":len(raw),"sha256":sha(raw),"elapsed_seconds":result["elapsed_seconds"],"rows":result["rows"]},sort_keys=True),flush=True)
sys.exit(0 if result["accepted"] else 2)
