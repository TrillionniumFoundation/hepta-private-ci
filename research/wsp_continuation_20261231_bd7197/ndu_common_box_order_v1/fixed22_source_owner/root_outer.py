#!/usr/bin/env python3
import os,sys,json,pathlib,signal,subprocess,time,hashlib
ROOT=pathlib.Path("/dev/shm/bd719729_wsp/ndu_common_box22_owner_v1")
assert len(sys.argv)==3 and sys.argv[1] in ("metadata","run")
mode,key=sys.argv[1:];assert len(key)==64 and all(c in "0123456789abcdef" for c in key)
out=ROOT/(mode+"_outer");out.mkdir(mode=0o700)
def sync_dir(path):
 fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(fd)
 finally:os.close(fd)
sync_dir(ROOT)
argv=[sys.executable,"-I","-B",str(ROOT/"run_once.py"),mode,key]
started=time.monotonic();expired=False
with (out/"stdout.log").open("xb") as so,(out/"stderr.log").open("xb") as se:
 p=subprocess.Popen(argv,stdin=subprocess.DEVNULL,stdout=so,stderr=se,start_new_session=True,cwd=ROOT)
 try:rc=p.wait(timeout=max(.001,10-(time.monotonic()-started)))
 except subprocess.TimeoutExpired:
   expired=True
   try:os.killpg(p.pid,signal.SIGKILL)
   except ProcessLookupError:pass
   rc=p.wait(timeout=3)
 so.flush();os.fsync(so.fileno());se.flush();os.fsync(se.fileno())
elapsed=time.monotonic()-started
obs={"schema":"hepta.root.mixed18.external-observation.v1","execution_id":"wsp-bd719729-ndu-common-box-fixed22-once-v1","mode":mode,"argv":argv,"wall_seconds":10,"bound_scope":"child success exit from before Popen; timeout sends process-group kill then allows at most 3 seconds to reap; outer log finalization is outside this child gate","cleanup_wait_seconds":3,"elapsed_to_reaped_exit":elapsed,"child_reaped":True,"child_exit_code":rc,"timeout":expired,"success_within_outer_bound":rc==0 and not expired and elapsed<10,"automatic_retry":False,"stdio":{}}
for n in ("stdout.log","stderr.log"):
 raw=(out/n).read_bytes();assert len(raw)<=65536;obs["stdio"][n]={"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
with (out/"OBSERVATION.json").open("xb") as f:f.write((json.dumps(obs,sort_keys=True,indent=2)+"\n").encode());f.flush();os.fsync(f.fileno())
sync_dir(out)
print(json.dumps(obs,sort_keys=True),flush=True)
raise SystemExit(0 if obs["success_within_outer_bound"] else 1)
