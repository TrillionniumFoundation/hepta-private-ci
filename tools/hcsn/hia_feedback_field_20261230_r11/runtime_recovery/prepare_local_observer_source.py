"""Prepare the frozen observer source locally without compiling, testing, or touching a service."""
import ast
import base64
import concurrent.futures
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import signal
import subprocess
import threading
import time
import urllib.parse
import urllib.request

BASE = Path("/workspace/scratch/3c210f35677b/runtime_local_observer_ee6104_v1")
CATALOG_SOURCE = Path("/workspace/scratch/3c210f35677b/prepare_raw2_runtime.py")
CATALOG_SOURCE_SHA256 = "b210a135f182b3c75573bd500499a633b2413faf2ea8bb1cf9e7ce26ba89073d"
REF = "ee6104c5008e589a57405c9857360b9ac10e8391"
EVIDENCE = "eb8c9cf2433fe8215f0ed5b1c7bf38005a231356"
PATCH_SHA = "3085b97fc353a3faec9ca573000203bba7dacc1505ef826bbcff2d557f933825"
NEXT_URL = "https://github.com/nextest-rs/nextest/releases/download/cargo-nextest-0.9.137/cargo-nextest-0.9.137-x86_64-unknown-linux-gnu.tar.gz"
NEXT_SHA = "38fd6275e111b200bbbed1bd2ae91cbb0d7edd28504879875cff2b3d96f3f311"
BEFORE = {
 "src/mcp/runtime/jobs.rs":"ea8699e69bb654988a78eb70e4a04bd4e2ac4aaa",
 "src/mcp/runtime/jobs_inventory_source.rs":"a4701b81bdb8d9d475acdc71e8e2c8a5e4837e52",
 "src/mcp/server.rs":"f33247cae3ebc9c53bbe58e83589329f05ec7ec0",
 "src/mcp/server_tests.rs":"7e76ef2aab6cbb2643c160aa7a12888b84cf494b"}
AFTER = {
 "src/mcp/runtime/jobs.rs":"8dad8368343c84fa35d4acc170f27c3f36a3d01d",
 "src/mcp/runtime/jobs_inventory_source.rs":"50c0700aafa58ec7def0c52e479a82823ce31748",
 "src/mcp/server.rs":"6479cd4fc53053fbc505927f9af3e4d6b867f4ce",
 "src/mcp/server_tests.rs":"f959f75abc61f8868ff97944df31cfea712d2edb",
 "src/mcp/runtime/jobs_record_observe.rs":"bc0aedb108205b3acecf7cdae4a49b554f9e88db",
 "src/mcp/runtime/jobs_record_observe_tests.rs":"c3931cb2c8fc923e6e75d6f0918f7c066379d6c4",
 "src/mcp/server_process_record_observe_tests.rs":"66bf8c177311d7974f55ca58ce643d3036fa730d"}


def blob(data):
 return hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
def identity(path):
 data=path.read_bytes()
 return dict(bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),git_blob=blob(data))
def main():
 began=time.monotonic();deadline=began+300
 BASE.mkdir(exist_ok=False)
 repo=BASE/"source";repo.mkdir()
 record=dict(schema="hepta.hcsn.observer.local-source-preparation.v1",
  runtime_ref=REF,accepted=False,files=[],failures=[],commands=[],
  compiled=0,tests=0,science=0,live_controller_calls=0,deployments=0,
  separate_remote_raw2_outcome="UNKNOWN",separate_hia_outcome="UNKNOWN",
  limits=dict(affinity=[0],address_space_bytes=268435456,cpu_seconds=120,wall_seconds=300,outer_seconds=335,threads=8))
 def save():
  tmp=BASE/"SOURCE_PREPARATION.tmp"
  tmp.write_text(json.dumps(record,indent=2)+"\n");os.replace(tmp,BASE/"SOURCE_PREPARATION.json")
 def stop(signum,frame): raise TimeoutError("Local source preparation deadline or supervisor signal")
 signal.signal(signal.SIGALRM,stop);signal.signal(signal.SIGTERM,stop);signal.setitimer(signal.ITIMER_REAL,300)
 threading.stack_size(1048576)
 os.sched_setaffinity(0,{0})
 resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
 resource.setrlimit(resource.RLIMIT_CPU,(120,120))
 resource.setrlimit(resource.RLIMIT_CORE,(0,0))
 def read_url(url,maximum):
  remaining=deadline-time.monotonic()
  if remaining<=0: raise TimeoutError("Fixed source deadline")
  with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"HCSN-fixed-local-source"}),timeout=min(10,remaining)) as r:
   raw=r.read(maximum+1)
  if len(raw)>maximum: raise ValueError("Source response bound")
  return raw
 def download(item):
  name,mode,sha,size=item
  if time.monotonic()>=deadline: raise TimeoutError("Fixed source deadline")
  data=read_url("https://raw.githubusercontent.com/TrillionniumFoundation/hepta-runtime/"+REF+"/"+urllib.parse.quote(name,safe="/"),size)
  if len(data)!=size or blob(data)!=sha: raise ValueError("Pinned source blob: "+name)
  target=repo/name;target.parent.mkdir(parents=True,exist_ok=True)
  with target.open("xb") as out: out.write(data)
  target.chmod(0o755 if mode=="100755" else 0o644)
  return dict(path=name,mode=mode,bytes=size,git_blob=sha,sha256=hashlib.sha256(data).hexdigest())
 def transfer(items):
  if any(row[1] not in ("100644","100755") or row[3]>16777216 for row in items): raise ValueError("Source file mode/size bound")
  if len(items)+len(record["files"])>2000 or sum(i[3] for i in items)+sum(i["bytes"] for i in record["files"])>67108864:
   raise ValueError("Fixed source aggregate bound")
  with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
   futures={pool.submit(download,item):item[0] for item in items}
   for future in concurrent.futures.as_completed(futures):
    try: record["files"].append(future.result())
    except Exception as exc: record["failures"].append(dict(path=futures[future],type=type(exc).__name__,message=str(exc)))
    if len(record["files"])%32==0: save()
  record["files"].sort(key=lambda x:x["path"]);save()
  if record["failures"]: raise RuntimeError("At least one source transfer failed")
 def command(name,args):
  item=dict(name=name,args=args,attempted=True,returned=False,reaped=None);record["commands"].append(item);save()
  child=None
  with (BASE/(name+".stdout")).open("xb") as out,(BASE/(name+".stderr")).open("xb") as err:
   try:
    child=subprocess.Popen(args,cwd=repo,stdin=subprocess.DEVNULL,stdout=out,stderr=err,start_new_session=True)
    item.update(pid=child.pid,returned=True);save()
    item["returncode"]=child.wait(timeout=min(30,max(.01,deadline-time.monotonic())))
   finally:
    if child is not None and child.poll() is None:
     try: os.killpg(child.pid,signal.SIGKILL)
     except ProcessLookupError: pass
     child.wait(timeout=5)
    item["reaped"]=None if child is None else child.returncode is not None;save()
  if item.get("returncode")!=0: raise RuntimeError(name+" failed")
 try:
  raw=CATALOG_SOURCE.read_bytes()
  if hashlib.sha256(raw).hexdigest()!=CATALOG_SOURCE_SHA256: raise ValueError("Frozen catalog carrier")
  values={}
  for node in ast.parse(raw).body:
   if isinstance(node,ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name) and node.targets[0].id in ("CATALOG_SHA256","CATALOG_GZIP_B64"):
    values[node.targets[0].id]=ast.literal_eval(node.value)
  raw=gzip.decompress(base64.b64decode(values["CATALOG_GZIP_B64"],validate=True))
  if hashlib.sha256(raw).hexdigest()!=values["CATALOG_SHA256"]: raise ValueError("Catalog bytes")
  catalog={row[0]:tuple(row) for row in json.loads(raw)}
  chosen={".agents",".github","config","deploy","examples","src","tests","vendor","workers"}
  selected=[row for name,row in sorted(catalog.items()) if "/" not in name or name.split("/",1)[0] in chosen]
  if len(selected)!=1266 or any(row[1] not in ("100644","100755") or row[3]>16777216 for row in selected): raise ValueError("Frozen source selection")
  record["catalog_sha256"]=values["CATALOG_SHA256"]
  record["initial_source_count"]=len(selected);record["initial_source_bytes"]=sum(x[3] for x in selected)
  record["files"].append(download(catalog["AGENTS.md"]));save()
  transfer([row for row in selected if row[0]!="AGENTS.md"])
  extra={}
  for rust in sorted((repo/"src").rglob("*.rs")):
   for match in re.finditer(r'include_(?:str|bytes)!\s*\(\s*"([^"]+)"',rust.read_text()):
    target=(rust.parent/match.group(1)).resolve()
    if not target.is_relative_to(repo.resolve()): raise ValueError("Embedded path outside frozen source")
    name=str(target.relative_to(repo))
    if not target.is_file():
     if name not in catalog: raise ValueError("Missing embedded source: "+name)
     extra[name]=catalog[name]
  if extra: transfer(list(extra.values()))
  record["extra_embedded_sources"]=sorted(extra)
  record["before"]={p:identity(repo/p) for p in BEFORE}
  if any(record["before"][p]["git_blob"]!=sha for p,sha in BEFORE.items()): raise ValueError("Exact baseline")
  patch=read_url("https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/"+EVIDENCE+"/research/ndu_portfolio_continuation_20261229/hia_process_record_observe_source_v1/source_packet/PROCESS_RECORD_OBSERVE_V1.patch",65536)
  if hashlib.sha256(patch).hexdigest()!=PATCH_SHA: raise ValueError("Pinned proposal patch")
  path=BASE/"ORIGINAL.patch";path.write_bytes(patch)
  command("apply_check",["/usr/bin/git","apply","--check",str(path)])
  command("apply",["/usr/bin/git","apply",str(path)])
  record["unformatted"]={p:identity(repo/p) for p in AFTER}
  if any(record["unformatted"][p]["git_blob"]!=sha for p,sha in AFTER.items()): raise ValueError("Exact original proposal bytes")
  record["accepted"]=True
 except BaseException as exc:
  record["failures"].append(dict(stage="preparation",type=type(exc).__name__,message=str(exc)))
 finally:
  signal.setitimer(signal.ITIMER_REAL,0)
  record["elapsed_seconds"]=time.monotonic()-began
  record["maxrss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
  record["observed_affinity"]=sorted(os.sched_getaffinity(0))
  save()
  summary={k:v for k,v in record.items() if k!="files"}
  summary["source_count"]=len(record["files"]);summary["source_bytes"]=sum(x["bytes"] for x in record["files"])
  summary["original_result_identity"]=identity(BASE/"SOURCE_PREPARATION.json")
  (BASE/"SOURCE_SUMMARY.json").write_text(json.dumps(summary,indent=2)+"\n")
  print(json.dumps(summary),flush=True)
 return 0 if record["accepted"] else 1
if __name__=="__main__":
 raise SystemExit(main())
