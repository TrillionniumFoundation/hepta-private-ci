"""Rebuild a pinned runtime source snapshot from hash-checked raw files; no live controller calls."""
import concurrent.futures
import hashlib
import io
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import tarfile
import time
import urllib.parse
import urllib.request

BASE = Path.home() / "work/hcsn-audit-3c210f35677b/process_record_observer_ee6104_v1"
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

def blob(raw):
 return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
def identity(path):
 raw=path.read_bytes()
 return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),git_blob=blob(raw))
def main():
 began=time.monotonic()
 deadline=began+360
 prior=(BASE/"PREPARATION_MINIMAL.json").read_bytes()
 if hashlib.sha256(prior).hexdigest()!="cb173dfe49606dd8e8c420657436f5c9101b7d2c7fa89d9534a1981fb08d674d":
  raise RuntimeError("Exact preceding terminal failed preparation")
 old=json.loads(prior)
 if old["accepted"] or any(x.get("reaped") is not True for x in old["steps"]):
  raise RuntimeError("Preceding owned children were not reaped")
 repo=BASE/"raw_snapshot";repo.mkdir(exist_ok=False)
 logs=BASE/"raw_logs";logs.mkdir(exist_ok=False)
 record=dict(schema="hepta.hcsn.observer.raw-source-preparation.v1",accepted=False,
  runtime_ref=REF,evidence_ref=EVIDENCE,steps=[],files=[],failures=[],
  preceding_result_sha256=hashlib.sha256(prior).hexdigest(),
  preceding_job_id="1a2cc9d3f29-13a23-4ec4",preceding_state="failed",
  source_only=True,science_replays=0,live_controller_reads=0,deployments=0,
  resource_limits=dict(wall_seconds=360,external_seconds=390,cpu_quota_percent=100,
   memory_max_bytes=1073741824,download_threads=8,max_source_bytes=67108864))
 env=dict(os.environ,GIT_TERMINAL_PROMPT="0",GIT_NO_LAZY_FETCH="1",
  GIT_LFS_SKIP_SMUDGE="1",HEPTA_HIA_BUILD_CONTRACT_PROFILE="default")
 def save():
  tmp=BASE/"RAW_PREPARATION.tmp"
  tmp.write_text(json.dumps(record,indent=2)+"\n")
  os.replace(tmp,BASE/"RAW_PREPARATION.json")
 def command(name,args,cwd=repo):
  remaining=deadline-time.monotonic()
  if remaining<=0: raise TimeoutError("Fixed raw source preparation deadline")
  row=dict(name=name,args=args,status="attempted",started=time.monotonic())
  record["steps"].append(row);save()
  child=None
  with (logs/(name+".stdout")).open("xb") as out,(logs/(name+".stderr")).open("xb") as err:
   try:
    child=subprocess.Popen(args,cwd=cwd,env=env,stdout=out,stderr=err,start_new_session=True)
    row["pid"]=child.pid;save()
    row["returncode"]=child.wait(timeout=min(60,remaining))
   finally:
    if child is not None and child.poll() is None:
     os.killpg(child.pid,signal.SIGTERM)
     try: child.wait(timeout=3)
     except subprocess.TimeoutExpired:
      os.killpg(child.pid,signal.SIGKILL);child.wait(timeout=3)
    row["elapsed_seconds"]=time.monotonic()-row["started"]
    row["reaped"]=None if child is None else child.returncode is not None
    row["status"]="completed" if row.get("returncode")==0 else "failed"
    save()
  if row.get("returncode")!=0: raise RuntimeError(name+" failed")
  return (logs/(name+".stdout")).read_bytes()
 def raw_get(url,maximum):
  remaining=deadline-time.monotonic()
  if remaining<=0: raise TimeoutError("Raw preparation fixed deadline")
  with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"HCSN-pinned-source-snapshot"}),timeout=min(20,remaining)) as response:
   raw=response.read(maximum+1)
  if len(raw)>maximum: raise RuntimeError("Bounded download exceeded size")
  return raw
 def download_file(item):
  name,mode,sha,size=item
  if time.monotonic()>=deadline: raise TimeoutError("Fixed download deadline")
  target=repo/name
  cached=BASE/"runtime"/name
  data=None
  if cached.is_file() and not cached.is_symlink() and cached.stat().st_size==size:
   candidate=cached.read_bytes()
   if blob(candidate)==sha: data=candidate
  origin="verified_original_worktree" if data is not None else "pinned_raw_https"
  if data is None:
   data=raw_get("https://raw.githubusercontent.com/TrillionniumFoundation/hepta-runtime/"+REF+"/"+urllib.parse.quote(name,safe="/"),size)
  if len(data)!=size or blob(data)!=sha: raise RuntimeError("Source blob mismatch: "+name)
  target.parent.mkdir(parents=True,exist_ok=True)
  with target.open("xb") as out: out.write(data)
  target.chmod(0o755 if mode=="100755" else 0o644)
  return dict(path=name,mode=mode,bytes=size,git_blob=sha,sha256=hashlib.sha256(data).hexdigest(),origin=origin)
 def transfer(items):
  if len(record["files"])+len(items)>2000 or sum(x["bytes"] for x in record["files"])+sum(x[3] for x in items)>67108864:
   raise RuntimeError("Fixed source count/byte bound")
  with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
   pending={pool.submit(download_file,item):item[0] for item in items}
   for future in concurrent.futures.as_completed(pending):
    try: record["files"].append(future.result())
    except BaseException as exc:
     record["failures"].append(dict(stage="source_download",path=pending[future],type=type(exc).__name__,message=str(exc)))
    if len(record["files"])%32==0: save()
  record["files"].sort(key=lambda x:x["path"]);save()
  if record["failures"]: raise RuntimeError("Source transfer failed; retained successful bytes")
 def stop(signum,frame):
  raise TimeoutError("Source supervisor signal "+str(signum))
 signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop)
 save()
 try:
  oldrepo=BASE/"runtime"
  actual=command("original_fetch_head",["/usr/bin/git","rev-parse","FETCH_HEAD"],oldrepo).decode().strip()
  if actual!=REF: raise RuntimeError("Fixed original commit")
  listing=command("original_tree",["/usr/bin/git","ls-tree","-r","-l","-z","FETCH_HEAD"],oldrepo)
  catalog={}
  for row in listing.split(b"\0"):
   if not row: continue
   header,path=row.split(b"\t",1);mode,kind,sha,size=header.decode().split()
   name=path.decode()
   if kind!="blob": continue
   if name.startswith("/") or any(x in ("",".","..") for x in name.split("/")): raise RuntimeError("Noncanonical source path")
   catalog[name]=(name,mode,sha,int(size))
  chosen={".agents",".github","config","deploy","examples","src","tests","vendor","workers"}
  selected=[item for name,item in sorted(catalog.items()) if "/" not in name or name.split("/",1)[0] in chosen]
  if any(item[1] not in ("100644","100755") or item[3]>16777216 for item in selected): raise RuntimeError("Selected source mode or file size")
  record["initial_source_count"]=len(selected);record["initial_source_bytes"]=sum(x[3] for x in selected);save()
  transfer(selected)
  embedded=[]
  needed={}
  for rust in sorted((repo/"src").rglob("*.rs")):
   for match in re.finditer(r'include_(?:str|bytes)!\s*\(\s*"([^"]+)"',rust.read_text()):
    target=(rust.parent/match.group(1)).resolve()
    if not target.is_relative_to(repo.resolve()): raise RuntimeError("Embedded path outside pinned source")
    name=str(target.relative_to(repo))
    embedded.append(dict(source=str(rust.relative_to(repo)),input=name))
    if not target.is_file():
     if name not in catalog: raise RuntimeError("Embedded source absent from fixed Git tree: "+name)
     item=catalog[name]
     if item[1] not in ("100644","100755") or item[3]>16777216: raise RuntimeError("Embedded mode/size")
     needed[name]=item
  if needed: transfer(list(needed.values()))
  record["literal_embedded_inputs"]=embedded
  record["literal_embedded_extra"]=sorted(needed)
  record["before"]={p:identity(repo/p) for p in BEFORE}
  if any(record["before"][p]["git_blob"]!=sha for p,sha in BEFORE.items()): raise RuntimeError("Exact proposed baseline")
  patch=raw_get("https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/"+EVIDENCE+"/research/ndu_portfolio_continuation_20261229/hia_process_record_observe_source_v1/source_packet/PROCESS_RECORD_OBSERVE_V1.patch",65536)
  if hashlib.sha256(patch).hexdigest()!=PATCH_SHA: raise RuntimeError("Exact original patch")
  patchpath=BASE/"RAW_ORIGINAL.patch";patchpath.write_bytes(patch)
  command("apply_check",["/usr/bin/git","apply","--check",str(patchpath)])
  command("apply",["/usr/bin/git","apply",str(patchpath)])
  record["unformatted"]={p:identity(repo/p) for p in AFTER}
  if any(record["unformatted"][p]["git_blob"]!=sha for p,sha in AFTER.items()): raise RuntimeError("Exact proposed unformatted bytes")
  cargo=str(Path.home()/".cargo/bin/cargo")
  command("rust_version",[str(Path.home()/".cargo/bin/rustc"),"+1.95.0","--version"])
  command("format",[cargo,"+1.95.0","fmt","--all"])
  command("format_check",[cargo,"+1.95.0","fmt","--all","--","--check"])
  original={x["path"]:x["git_blob"] for x in record["files"]}
  changed=[name for name,sha in original.items() if identity(repo/name)["git_blob"]!=sha]
  new=[str(p.relative_to(repo)) for p in repo.rglob("*") if p.is_file() and str(p.relative_to(repo)) not in original]
  if set(changed+new)!=set(AFTER): raise RuntimeError("Formatting changed an unexpected source path")
  record["formatted"]={p:identity(repo/p) for p in AFTER}
  raw=raw_get(NEXT_URL,16777216)
  if hashlib.sha256(raw).hexdigest()!=NEXT_SHA: raise RuntimeError("Pinned nextest release")
  (BASE/"raw-nextest-0.9.137.tar.gz").write_bytes(raw)
  with tarfile.open(fileobj=io.BytesIO(raw),mode="r:gz") as archive:
   found=[m for m in archive.getmembers() if m.name.rsplit("/",1)[-1]=="cargo-nextest" and m.isfile()]
   if len(found)!=1 or found[0].size>67108864: raise RuntimeError("Nextest member")
   binary=archive.extractfile(found[0]).read()
  exe=BASE/"bin/cargo-nextest";exe.write_bytes(binary);exe.chmod(0o700)
  record["nextest_binary"]=identity(exe)
  version=command("nextest_version",[str(exe),"--version"]).decode()
  if not version.startswith("cargo-nextest 0.9.137"): raise RuntimeError("Exact nextest version")
  record["accepted"]=True
 except BaseException as exc:
  record["failures"].append(dict(stage="preparation",type=type(exc).__name__,message=str(exc)))
 finally:
  record["elapsed_seconds"]=time.monotonic()-began;save()
  print(json.dumps({key:val for key,val in record.items() if key not in ("files","literal_embedded_inputs")}),flush=True)
 return 0 if record["accepted"] else 1
if __name__=="__main__":
 raise SystemExit(main())
