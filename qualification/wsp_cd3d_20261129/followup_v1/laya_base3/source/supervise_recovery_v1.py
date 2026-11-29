import hashlib,json,os,signal,subprocess,time
from pathlib import Path
ROOT=Path("/home/qq/.local/share/hepta-research/laya-fixed-base-byte-recovery-cd3d-20261129-v1")
os.umask(0o077)
worker=ROOT/"recover_fixed_base_v1.py"
assert hashlib.sha256(worker.read_bytes()).hexdigest()=="bc42a6c5c9700372d2443dd02fca5cc627c434470852b0dc91e65245b1e48656"
with (ROOT/"CLAIM_V1.json").open("x") as f:json.dump({"idempotency_key":"neuron-laya-fixed-public-base-recovery-20261129-v1","fixed_bytes":643835514,"wall_seconds":1800,"source_only_recovery":True,"new_model_execution":0},f,sort_keys=True)
start=time.monotonic();p=None;timeout=False
with (ROOT/"STDOUT.txt").open("xb") as out,(ROOT/"STDERR.txt").open("xb") as err:
 p=subprocess.Popen(["/usr/bin/python3","-B",str(worker)],stdin=subprocess.DEVNULL,stdout=out,stderr=err,start_new_session=True,cwd=ROOT)
 try:p.wait(timeout=1800)
 except subprocess.TimeoutExpired:
  timeout=True;os.killpg(p.pid,signal.SIGTERM)
  try:p.wait(timeout=5)
  except subprocess.TimeoutExpired:os.killpg(p.pid,signal.SIGKILL);p.wait(timeout=5)
 out.flush();err.flush();os.fsync(out.fileno());os.fsync(err.fileno())
result={"schema":"hepta.laya.public-base-recovery-process.v1","exit_code":p.returncode,"reaped":p.returncode is not None,"timed_out":timeout,"seconds":time.monotonic()-start,"worker_sha256":"bc42a6c5c9700372d2443dd02fca5cc627c434470852b0dc91e65245b1e48656","nn_forward_calls":0,"scientific_model_runs":0}
for name in ("STDOUT.txt","STDERR.txt","RECOVERY_RESULT_V1.json"):
 path=ROOT/name
 if path.exists():b=path.read_bytes();result[name]={"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
body=(json.dumps(result,indent=2,sort_keys=True)+"\n").encode()
with (ROOT/"PROCESS_V1.json").open("xb") as f:f.write(body);f.flush();os.fsync(f.fileno())
print(json.dumps(result,sort_keys=True),flush=True)
raise SystemExit(0 if p.returncode==0 and not timeout else 1)
