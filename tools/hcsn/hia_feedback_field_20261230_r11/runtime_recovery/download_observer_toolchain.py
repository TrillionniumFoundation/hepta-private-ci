"""Download only official SHA-pinned toolchain bytes; no install, compile, test, or live service."""
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import threading
import time
import urllib.request
BASE=Path("/workspace/scratch/3c210f35677b/runtime_local_toolchain/archives_v1")
FILES=[{"name":"rustc.tar.xz","url":"https://static.rust-lang.org/dist/2026-04-16/rustc-1.95.0-x86_64-unknown-linux-gnu.tar.xz","sha256":"8426a3d170a5879f5682f5fbdd024a1779b3951e7baba685af2d6dc32a6dfc15","max_bytes":134217728},{"name":"cargo.tar.xz","url":"https://static.rust-lang.org/dist/2026-04-16/cargo-1.95.0-x86_64-unknown-linux-gnu.tar.xz","sha256":"e74edd2cf7d0f1f1383b4f00eb90c843750bc489e2ccf7214e6476678a907425","max_bytes":134217728},{"name":"rust-std.tar.xz","url":"https://static.rust-lang.org/dist/2026-04-16/rust-std-1.95.0-x86_64-unknown-linux-gnu.tar.xz","sha256":"047ea7098803d3500fa1072e9cee5392697e21525559e4458128a2bf874aa382","max_bytes":134217728},{"name":"rustfmt-preview.tar.xz","url":"https://static.rust-lang.org/dist/2026-04-16/rustfmt-1.95.0-x86_64-unknown-linux-gnu.tar.xz","sha256":"f1b2a7301513ffdd95ebf22ebbdd932e4d17fc806f748d93924740d0297b1396","max_bytes":134217728},{"name":"clippy-preview.tar.xz","url":"https://static.rust-lang.org/dist/2026-04-16/clippy-1.95.0-x86_64-unknown-linux-gnu.tar.xz","sha256":"ac779bc9839dd47180806b133e4e2563c4a34716284cd5b8fede8ef289f452ca","max_bytes":134217728},{"name":"rustup-init","url":"https://static.rust-lang.org/rustup/dist/x86_64-unknown-linux-gnu/rustup-init","sha256":"dd881cd289f588cae10e098b675fe77e2dc66cba7246a2ef2381f33a0f363c13","max_bytes":33554432},{"name":"cargo-nextest-0.9.137.tar.gz","url":"https://github.com/nextest-rs/nextest/releases/download/cargo-nextest-0.9.137/cargo-nextest-0.9.137-x86_64-unknown-linux-gnu.tar.gz","sha256":"38fd6275e111b200bbbed1bd2ae91cbb0d7edd28504879875cff2b3d96f3f311","max_bytes":16777216}]
def main():
 BASE.mkdir(exist_ok=False)
 started=time.monotonic();deadline=started+300
 record=dict(schema="hepta.hcsn.observer.local-toolchain-download.v1",accepted=False,
  official_channel_manifest_sha256="821ff14e4c4a1cbe1e8915f35aff0a3fbbdf8d293ad48ab8f31e3b0440c581f9",
  files=[],failures=[],installations=0,compilations=0,tests=0,science=0,
  limits=dict(affinity=[0],address_space_bytes=134217728,cpu_seconds=120,wall_seconds=300,outer_seconds=335,threads=2))
 def save():
  tmp=BASE/"DOWNLOADS.tmp";tmp.write_text(json.dumps(record,indent=2)+"\n")
  os.replace(tmp,BASE/"DOWNLOADS.json")
 def stop(signum,frame): raise TimeoutError("Fixed toolchain download deadline")
 signal.signal(signal.SIGALRM,stop);signal.signal(signal.SIGTERM,stop);signal.setitimer(signal.ITIMER_REAL,300)
 os.sched_setaffinity(0,{0});threading.stack_size(1048576)
 resource.setrlimit(resource.RLIMIT_AS,(134217728,134217728))
 resource.setrlimit(resource.RLIMIT_CPU,(120,120));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
 budget={"received":0,"retained":0};budget_lock=threading.Lock()
 def download(item):
  began=time.monotonic();sha=hashlib.sha256();count=0
  path=BASE/(item["name"]+".part")
  remaining=deadline-time.monotonic()
  if remaining<=0: raise TimeoutError("Fixed download deadline")
  with urllib.request.urlopen(urllib.request.Request(item["url"],headers={"User-Agent":"HCSN-pinned-toolchain"}),timeout=min(15,remaining)) as response,path.open("xb") as out:
   while True:
    if time.monotonic()>=deadline: raise TimeoutError("Fixed download deadline")
    data=response.read(1048576)
    if not data: break
    count+=len(data)
    if count>item["max_bytes"]: raise ValueError("Toolchain per-file bound")
    with budget_lock:
     budget["received"]+=len(data)
     if budget["retained"]+len(data)>268435456: raise ValueError("Fixed retained download byte bound")
     budget["retained"]+=len(data)
    sha.update(data);out.write(data)
  if sha.hexdigest()!=item["sha256"]: raise ValueError("Pinned official component differs")
  os.replace(path,BASE/item["name"])
  return dict(name=item["name"],url=item["url"],bytes=count,sha256=sha.hexdigest(),elapsed_seconds=time.monotonic()-began)
 save()
 try:
  with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
   pending={pool.submit(download,item):item["name"] for item in FILES}
   for future in concurrent.futures.as_completed(pending):
    try: record["files"].append(future.result())
    except BaseException as exc: record["failures"].append(dict(name=pending[future],type=type(exc).__name__,message=str(exc)))
    save()
  if record["failures"] or len(record["files"])!=7: raise RuntimeError("Incomplete fixed toolchain bytes")
  if sum(x["bytes"] for x in record["files"])>268435456: raise ValueError("Fixed aggregate download bound")
  record["accepted"]=True
 except BaseException as exc: record["failures"].append(dict(stage="download",type=type(exc).__name__,message=str(exc)))
 finally:
  signal.setitimer(signal.ITIMER_REAL,0)
  record["elapsed_seconds"]=time.monotonic()-started
  record["actual_download_budget"]=budget
  record["maxrss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
  record["observed_affinity"]=sorted(os.sched_getaffinity(0));save()
  print(json.dumps(record),flush=True)
 return 0 if record["accepted"] else 1
if __name__=="__main__": raise SystemExit(main())
