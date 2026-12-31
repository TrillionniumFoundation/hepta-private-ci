"""Materialize the source closure after two confirmed preparation failures; no live controller calls."""
import hashlib
import io
import json
import os
import re
from pathlib import Path
import signal
import subprocess
import tarfile
import time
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
def identity(path):
 b=path.read_bytes()
 return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest(),
  git_blob=hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest())
def save(obj):
 path=BASE/"PREPARATION_MINIMAL.json"
 tmp=BASE/"PREPARATION_MINIMAL.tmp"
 tmp.write_text(json.dumps(obj,indent=2)+"\n")
 os.replace(tmp,path)
def main():
 began=time.monotonic()
 deadline=began+360
 prior=(BASE/"PREPARATION_RESUME.json").read_bytes()
 if hashlib.sha256(prior).hexdigest()!="0c01a2a7ffbf54adec0c15bf0fba07a24a5fbd9131bb5077f96b7899ef4cccd3":
  raise RuntimeError("Exact failed original preparation")
 prior_record=json.loads(prior)
 if prior_record["accepted"] or any(step.get("reaped") is not True for step in prior_record["steps"]):
  raise RuntimeError("Original controlled children not reaped")
 logs=BASE/"minimal_logs";logs.mkdir(exist_ok=False)
 repo=BASE/"runtime"
 binpath=BASE/"bin"
 if not repo.is_dir() or not binpath.is_dir(): raise RuntimeError("Existing isolated source paths")
 record=dict(schema="hepta.hcsn.observer.isolated-preparation-minimal.v1",accepted=False,
  runtime_ref=REF,evidence_ref=EVIDENCE,steps=[],science_replays=0,
  preceding_preparation_sha256=hashlib.sha256(prior).hexdigest(),
  preceding_durable_job_id="1a2cc92877a-13a23-4e6b",preceding_durable_state="failed",
  real_controller_reads=0,service_deployments=0,failures=[])
 env=dict(os.environ,GIT_TERMINAL_PROMPT="0",GIT_LFS_SKIP_SMUDGE="1",
  HEPTA_HIA_BUILD_CONTRACT_PROFILE="default")
 def command(name,args):
  limit=max(.01,min(240,deadline-time.monotonic()))
  item=dict(name=name,args=args,started_monotonic=time.monotonic(),status="attempted")
  record["steps"].append(item);save(record)
  child=None
  with (logs/(name+".stdout")).open("xb") as out,(logs/(name+".stderr")).open("xb") as err:
   try:
    child=subprocess.Popen(args,cwd=repo,env=env,stdout=out,stderr=err,start_new_session=True)
    item["pid"]=child.pid;save(record)
    item["returncode"]=child.wait(timeout=limit)
   finally:
    if child is not None and child.poll() is None:
     os.killpg(child.pid,signal.SIGTERM)
     try: child.wait(timeout=3)
     except subprocess.TimeoutExpired:
      os.killpg(child.pid,signal.SIGKILL);child.wait(timeout=3)
    item["elapsed_seconds"]=time.monotonic()-item["started_monotonic"]
    item["reaped"]=None if child is None else child.returncode is not None
    item["status"]="completed" if item.get("returncode")==0 else "failed"
    save(record)
  if item.get("returncode")!=0: raise RuntimeError(name+" failed")
  if time.monotonic()>deadline: raise TimeoutError("Fixed 360-second resumed preparation")
  return (logs/(name+".stdout")).read_text()
 def download(name,url,expected,maximum):
  target=BASE/name
  with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"HCSN-fixed-source-recovery"}),timeout=min(45,max(1,deadline-time.monotonic()))) as response:
   raw=response.read(maximum+1)
  if len(raw)>maximum or hashlib.sha256(raw).hexdigest()!=expected: raise RuntimeError("Pinned download "+name)
  target.write_bytes(raw)
  record.setdefault("downloads",{})[name]=identity(target);save(record)
  return raw
 def stop(signum,frame):
  raise TimeoutError("Original preparation supervisor signal "+str(signum))
 signal.signal(signal.SIGTERM,stop)
 signal.signal(signal.SIGINT,stop)
 try:
  fetched=command("original_fetch_head",["/usr/bin/git","rev-parse","FETCH_HEAD"]).strip()
  if fetched!=REF: raise RuntimeError("Original fetched immutable commit")
  if (repo/".git/index.lock").exists(): raise RuntimeError("Existing checkout lock; no lock deletion")
  command("git_sparse_paths",["/usr/bin/git","sparse-checkout","set",".agents",".github","config","deploy","examples","src","tests","vendor","workers"])
  command("git_checkout",["/usr/bin/git","checkout","--detach","FETCH_HEAD"])
  actual=command("git_head",["/usr/bin/git","rev-parse","HEAD"]).strip()
  if actual!=REF: raise RuntimeError("Pinned runtime commit")
  includes=[]
  missing=[]
  for rust in sorted((repo/"src").rglob("*.rs")):
   for match in re.finditer(r'include_(?:str|bytes)!\s*\(\s*"([^"]+)"',rust.read_text()):
    target=(rust.parent/match.group(1)).resolve()
    if not target.is_relative_to(repo.resolve()): raise RuntimeError("Embedded input outside pinned source")
    row=dict(source=str(rust.relative_to(repo)),input=str(target.relative_to(repo)),exists=target.is_file())
    includes.append(row)
    if not row["exists"]: missing.append(row)
  record["literal_embedded_input_count"]=len(includes)
  record["literal_embedded_missing"]=missing
  (BASE/"MINIMAL_INCLUDE_CLOSURE.json").write_text(json.dumps(includes,indent=2)+"\n")
  save(record)
  if missing: raise RuntimeError("Missing pinned embedded inputs; do not compile partial closure")
  record["before"]={p:identity(repo/p) for p in BEFORE}
  if any(record["before"][p]["git_blob"]!=sha for p,sha in BEFORE.items()): raise RuntimeError("Patch baseline bytes")
  patch_url="https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/"+EVIDENCE+"/research/ndu_portfolio_continuation_20261229/hia_process_record_observe_source_v1/source_packet/PROCESS_RECORD_OBSERVE_V1.patch"
  download("ORIGINAL.patch",patch_url,PATCH_SHA,65536)
  command("apply_check",["/usr/bin/git","apply","--check",str(BASE/"ORIGINAL.patch")])
  command("apply",["/usr/bin/git","apply",str(BASE/"ORIGINAL.patch")])
  record["unformatted"]={p:identity(repo/p) for p in AFTER}
  if any(record["unformatted"][p]["git_blob"]!=sha for p,sha in AFTER.items()): raise RuntimeError("Exact proposed source after patch")
  cargo=str(Path.home()/".cargo/bin/cargo")
  command("rust_version",[str(Path.home()/".cargo/bin/rustc"),"+1.95.0","--version"])
  command("format",[cargo,"+1.95.0","fmt","--all"])
  command("format_check",[cargo,"+1.95.0","fmt","--all","--","--check"])
  changed=command("changed_files",["/usr/bin/git","diff","--name-only"]).splitlines()
  untracked=command("new_files",["/usr/bin/git","ls-files","--others","--exclude-standard"]).splitlines()
  if set(changed+untracked)!=set(AFTER): raise RuntimeError("Formatting touched unexpected files")
  record["formatted"]={p:identity(repo/p) for p in AFTER}
  diff=command("formatted_diff",["/usr/bin/git","diff","--binary"])
  (BASE/"FORMATTED_TRACKED.patch").write_text(diff)
  raw=download("nextest-0.9.137.tar.gz",NEXT_URL,NEXT_SHA,16*1024**2)
  with tarfile.open(fileobj=io.BytesIO(raw),mode="r:gz") as archive:
   matches=[m for m in archive.getmembers() if m.name.rsplit("/",1)[-1]=="cargo-nextest" and m.isfile()]
   if len(matches)!=1 or matches[0].size>64*1024**2: raise RuntimeError("Exact nextest binary member")
   binary=archive.extractfile(matches[0]).read()
  path=binpath/"cargo-nextest";path.write_bytes(binary);path.chmod(0o700)
  record["nextest_binary"]=identity(path)
  version=command("nextest_version",[str(path),"--version"])
  if not version.startswith("cargo-nextest 0.9.137"): raise RuntimeError("Pinned nextest version")
  record["accepted"]=True
 except BaseException as exc:
  record["failures"].append(dict(type=type(exc).__name__,message=str(exc)))
 finally:
  record["elapsed_seconds"]=time.monotonic()-began
  save(record)
  print(json.dumps(record),flush=True)
 return 0 if record["accepted"] else 1
if __name__=="__main__":
 raise SystemExit(main())
