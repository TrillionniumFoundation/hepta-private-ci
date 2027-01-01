"""Source-only deterministic renderer. Requires Root's actual two admission files."""
from __future__ import annotations
import argparse,base64,hashlib,json,os,resource,signal,time,zlib
from pathlib import Path
START=time.monotonic()
def stop(signum,frame):raise TimeoutError("renderer bound")
signal.signal(signal.SIGALRM,stop);signal.signal(signal.SIGXCPU,stop)
signal.setitimer(signal.ITIMER_REAL,10)
resource.setrlimit(resource.RLIMIT_CPU,(5,6));resource.setrlimit(resource.RLIMIT_AS,(134217728,134217728))
def need(v,m):
 if not v:raise RuntimeError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def desc(p,relative):
 b=p.read_bytes();return {"path":relative,"bytes":len(b),"sha256":sha(b),"content":b.decode("utf-8")}
def compressed(o):
 b=json.dumps(o,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()
 return base64.b64encode(zlib.compress(b,9)).decode()
def main():
 p=argparse.ArgumentParser();p.add_argument("--source-root",required=True)
 p.add_argument("--review",required=True);p.add_argument("--admission",required=True)
 a=p.parse_args();root=Path(a.source_root).resolve()
 freeze=desc(root/"SOURCE_FREEZE.json","SOURCE_FREEZE.json");sf=json.loads(freeze["content"])
 files=[]
 for d in sf["files"]:
  rel=Path(d["path"]);need(not rel.is_absolute() and ".." not in rel.parts,"source relative")
  f=desc(root/rel,d["path"]);need(f["bytes"]==d["bytes"] and f["sha256"]==d["sha256"],"frozen original source")
  files.append(f)
 files.append(freeze);by={f["path"]:f for f in files};need(len(by)==len(files),"unique source")
 review=desc(Path(a.review),"FINAL_EXECUTION_REVIEW.json")
 admission=desc(Path(a.admission),"ROOT_ADMISSION.json");r=json.loads(review["content"]);ad=json.loads(admission["content"])
 need(r["schema"]=="hepta.diagnosis-repair.colab-current-source-review.v1"
      and r["review_pass"] is True and r["scientific_execution_admitted"] is True
      and r["source_freeze_sha256"]==freeze["sha256"]
      and r["fixed_inputs_sha256"]==by["FIXED_INPUTS.json"]["sha256"]
      and r["cloud_metadata_sha256"]==by["CLOUD_METADATA.json"]["sha256"],"real independent review")
 need(ad["schema"]=="hepta.diagnosis-repair.colab-root-admission.v1"
      and ad["scientific_execution_admitted"] is True
      and ad["independent_review_sha256"]==review["sha256"]
      and ad["source_freeze_sha256"]==freeze["sha256"],"Root actual admission")
 package={"schema":"hepta.diagnosis-repair.cloud-source-package.v1","files":files}
 auth={"schema":"hepta.diagnosis-repair.cloud-authorization-package.v1",
       "independent_review":review,"root_admission":admission}
 trailer="\nif __name__ == '__main__':\n raise SystemExit(submission_main("+repr(compressed(package))+","+repr(compressed(auth))+"))\n"
 final=(by["source/cloud_entry.py"]["content"]+trailer).encode()
 need(len(final)<=262144,"normal public source cap")
 compile(final,"final_submission.py","exec",dont_inherit=True,optimize=0)
 out=root/"final_submission.py";fd=os.open(out,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 try:
  with os.fdopen(fd,"wb",closefd=False) as f:f.write(final);f.flush();os.fsync(f.fileno())
 finally:os.close(fd)
 fd=os.open(root,os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(fd)
 finally:os.close(fd)
 need(out.read_bytes()==final,"renderer readback")
 print(json.dumps({"schema":"hepta.diagnosis-repair.colab-render-receipt.v1","source_freeze_sha256":freeze["sha256"],
  "final_source":{"path":str(out),"bytes":len(final),"sha256":sha(final)},
  "independent_review_sha256":review["sha256"],"root_admission_sha256":admission["sha256"],
  "compile_only":1,"scientific_calls":0,"elapsed_after_fsync_s":time.monotonic()-START},sort_keys=True))
if __name__=="__main__":main()
