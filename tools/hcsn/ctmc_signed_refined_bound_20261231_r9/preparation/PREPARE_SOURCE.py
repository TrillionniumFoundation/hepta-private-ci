import os,resource,time,signal
START=time.monotonic()
signal.signal(signal.SIGALRM,signal.SIG_DFL);signal.alarm(20)
cpu=min(os.sched_getaffinity(0));os.sched_setaffinity(0,{cpu})
resource.setrlimit(resource.RLIMIT_AS,(134217728,134217728))
resource.setrlimit(resource.RLIMIT_CPU,(15,20))
resource.setrlimit(resource.RLIMIT_FSIZE,(8388608,8388608))
import ast,hashlib,json,sys,uuid
from pathlib import Path
root=Path("/home/qian-qi/work/hcsn-audit-3c210f35677b/ctmc_signed_refined_r9_source_v1")
body=sys.stdin.buffer.read(1048577)
if len(body)>1048576: raise ValueError("Bounded source-only input")
payload=json.loads(body)
files=payload["files"]
if set(files)!={"arithmetic.py","model.py","legacy_signed.py","refined_qualify.py","THEORY_ZH.md","PROTOCOL_ZH.md"}: raise ValueError("Source set")
if root.exists(): raise ValueError("Preparation directory exists; recover original operation")
if os.statvfs(root.parent).f_bavail*os.statvfs(root.parent).f_frsize<67108864: raise ValueError("Preparation capacity")
root.mkdir()
prepdir=root/"preparation";prepdir.mkdir()
(prepdir/"PREPARATION_INPUTS.json").write_bytes(body)
(prepdir/"PREPARE_SOURCE.py").write_text(payload["preparer"])
receipt={"schema":"hepta.hcsn.r9.source-preparation.v1","execution_id":str(uuid.uuid4()),"status":"started","new_scientific_calls":0,"imports_of_scientific_modules":0,"files":[],"ast":[],"affinity":sorted(os.sched_getaffinity(0)),"limits":{"as":list(resource.getrlimit(resource.RLIMIT_AS)),"cpu":list(resource.getrlimit(resource.RLIMIT_CPU)),"fsize":list(resource.getrlimit(resource.RLIMIT_FSIZE))},"input_bytes":len(body),"input_sha256":hashlib.sha256(body).hexdigest(),"output_directory":str(root)}
def save():
 p=prepdir/"PREPARATION_RECEIPT.json";p.write_text(json.dumps(receipt,indent=2)+"\n")
save()
try:
 for name,text in files.items():
  row={"path":name,"status":"started"};receipt["files"].append(row);save()
  raw=text.encode()
  if len(raw)>1048576: raise ValueError("Bounded file")
  (root/name).write_bytes(raw)
  if (root/name).read_bytes()!=raw: raise ValueError("Exact file readback")
  row.update(status="completed",bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
  if name.endswith(".py"):
   ast.parse(text,filename=name);receipt["ast"].append({"path":name,"status":"parsed"})
  save()
 expected={"arithmetic.py":"a055db0870d8cb0f7413bd7a6619ecb1b3301b8adcb7ba62c78e8b49014ab149","model.py":"43cd3e8a817d8b51642a63309744fbcf2d9decff6e60af7ab5ce140cb09154c5","legacy_signed.py":"7ddc056d353f7ddec21628ceada64b001f9c25270c031f0c29e30437e11e5f47"}
 for row in receipt["files"]:
  if row["path"] in expected and row["sha256"]!=expected[row["path"]]: raise ValueError("Unchanged dependency mismatch")
 manifest={"schema":"hepta.hcsn.ctmc-signed-refined-source.v1","request_id":"hcsn-ctmc-signed-refined-r9-20261231-v1","files":[{k:row[k] for k in ("path","bytes","sha256")} for row in receipt["files"]]}
 m=(json.dumps(manifest,indent=2)+"\n").encode();(root/"SOURCE_MANIFEST.json").write_bytes(m)
 receipt["manifest"]=manifest;receipt["manifest_bytes"]=len(m);receipt["manifest_sha256"]=hashlib.sha256(m).hexdigest()
 receipt["status"]="completed";receipt["accepted"]=True
except BaseException as e:
 receipt.update(status="failed",accepted=False,error=repr(e))
finally:
 receipt["seconds"]=time.monotonic()-START
 receipt["maximum_rss_bytes"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
 save()
 print(json.dumps(receipt,sort_keys=True),flush=True)
raise SystemExit(0 if receipt["accepted"] else 2)
