"""Metadata-only source renderer; imports no task or numerical package."""
import time
START=time.monotonic()
import argparse,ast,base64,hashlib,json,os,resource,signal,stat,zlib
from pathlib import Path
CAP=262144
def need(ok,msg):
 if not ok:raise RuntimeError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def wire(x):return (json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)+"\n").encode()
def stop(*a):raise TimeoutError("renderer deadline")
def due():need(time.monotonic()<START+10,"renderer deadline")
def read(p,cap):
 due();p=Path(p);need(p.parent.resolve()==p.parent,"no parent symlink")
 fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
 with os.fdopen(fd,"rb") as f:
  a=os.fstat(f.fileno());need(stat.S_ISREG(a.st_mode) and a.st_size<=cap,"bounded source")
  b=f.read(cap+1);z=os.fstat(f.fileno())
 need((a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==(z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns,z.st_ctime_ns) and len(b)==a.st_size,"stable read")
 return b
def create(p,b):
 due();need(len(b)<=CAP,"output cap")
 fd=os.open(p,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
 with os.fdopen(fd,"wb") as f:
  need(f.write(b)==len(b),"full write");f.flush();os.fsync(f.fileno())
 fd=os.open(Path(p).parent,os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(fd)
 finally:os.close(fd)
def main():
 signal.signal(signal.SIGALRM,stop);signal.signal(signal.SIGXCPU,stop)
 signal.setitimer(signal.ITIMER_REAL,max(.001,START+10-time.monotonic()))
 resource.setrlimit(resource.RLIMIT_CPU,(5,6));resource.setrlimit(resource.RLIMIT_AS,(256*1024**2,)*2)
 resource.setrlimit(resource.RLIMIT_FSIZE,(CAP,)*2);resource.setrlimit(resource.RLIMIT_CORE,(0,0))
 p=argparse.ArgumentParser()
 for name in ("root","freeze-sha256","review-sha256","admission-sha256","output"):p.add_argument("--"+name,required=True)
 a=p.parse_args();root=Path(a.root);need(root.is_absolute() and root.resolve()==root,"exact root")
 fr=read(root/"SOURCE_FREEZE.json",65536);rr=read(root/"ROOT_SOURCE_REVIEW.json",65536);ar=read(root/"ROOT_ADMISSION.json",65536)
 need((sha(fr),sha(rr),sha(ar))==(a.freeze_sha256,a.review_sha256,a.admission_sha256),"control identities")
 f=json.loads(fr);r=json.loads(rr);ad=json.loads(ar)
 need(f["schema"]=="hepta.wsp-compiler.source-freeze.v1" and f["execution_id"]=="wsp-compiler-semantics-bd719729-v1","freeze identity")
 need(r["review_pass"] is True and r["source_freeze_sha256"]==sha(fr),"actual review")
 need(ad["execution_id"]==f["execution_id"] and ad["scientific_execution_admitted"] is True and ad["production_adoption_admitted"] is False and ad["source_freeze_sha256"]==sha(fr) and ad["source_review_sha256"]==sha(rr),"actual root admission")
 files=[];seen=set();total=0
 for d in f["files"]:
  name=d["path"];q=Path(name)
  need(type(name)is str and not q.is_absolute() and q.as_posix()==name and ".."not in q.parts and "."not in q.parts and name not in seen,"unique safe source")
  seen.add(name);b=read(root/q,512*1024)
  need(len(b)==d["bytes"] and sha(b)==d["sha256"],"frozen source")
  if q.suffix==".py":ast.parse(b.decode("utf-8"),filename=name)
  total+=len(b);files.append(dict(path=name,bytes=len(b),sha256=sha(b),content=b.decode("utf-8")))
 need(len(files)<40 and total+len(fr)<=512*1024,"source cap")
 files.append(dict(path="SOURCE_FREEZE.json",bytes=len(fr),sha256=sha(fr),content=fr.decode()))
 raw=wire(dict(schema="hepta.wsp-compiler.source-package.v1",files=files))
 auth=wire(dict(source_review=rr.decode(),root_admission=ar.decode()))
 need(len(raw)<=1024**2 and len(auth)<=65536,"decompressed caps")
 enc=base64.b64encode(zlib.compress(raw,9)).decode();ae=base64.b64encode(zlib.compress(auth,9)).decode()
 entry=read(root/"source/cloud_entry.py",65536)
 out=entry+("\nif __name__ == \"__main__\":\n    raise SystemExit(submission_main("+repr(enc)+","+repr(ae)+"))\n").encode()
 need(len(out)<=CAP,"public source cap");ast.parse(out.decode())
 target=Path(a.output);need(target.is_absolute() and target.parent==root,"bound output")
 create(target,out);need(read(target,CAP)==out,"complete readback")
 result=dict(schema="hepta.wsp-compiler.render-receipt.v1",source_freeze_sha256=sha(fr),source_review_sha256=sha(rr),root_admission_sha256=sha(ar),frozen_files=len(files)-1,frozen_bytes=total,source_package_bytes=len(raw),rendered=dict(path=str(target),bytes=len(out),sha256=sha(out)),source_AST_only=True,scientific_calls=0,model_imports=0,wall_before_receipt_fsync_s=time.monotonic()-START)
 create(root/"RENDER_RESULT.json",wire(result));due();print(json.dumps(result,sort_keys=True),flush=True)
if __name__=="__main__":main()

