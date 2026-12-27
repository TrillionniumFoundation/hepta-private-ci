"""Original candidate utility receipt read only; no native or model invocation."""
import hashlib,json,os,stat,sys,time
from pathlib import Path
started=time.monotonic();c=json.loads(sys.stdin.read())
def read(p,expected):
 p=Path(p)
 if p.resolve()!=p:raise RuntimeError("PATH")
 fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC|os.O_NONBLOCK)
 try:
  a=os.fstat(fd);stamp=lambda v:(v.st_dev,v.st_ino,v.st_size,v.st_mtime_ns,v.st_ctime_ns)
  if not stat.S_ISREG(a.st_mode) or a.st_size>1048576:raise RuntimeError("FILE")
  raw=os.read(fd,1048577);b=os.fstat(fd)
  if stamp(a)!=stamp(b) or stamp(b)!=stamp(p.lstat()) or hashlib.sha256(raw).hexdigest()!=expected:raise RuntimeError("PIN")
  return json.loads(raw)
 finally:os.close(fd)
j=read(c["job"],"6aa613e66402422a3a3e8061d5d4b64543579e4823518dd39cccd2d39131b5a5")
a=read(c["candidate"],"4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9")
if a["adapter_sha256"]!="94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0" or a["native_binary_sha256"]!=j["native_binary_sha256"]:raise RuntimeError("IDENTITY")
u=a["utility"]
if u["native_source_sha"]!="78fdb0cf8537e3a84fc6e0a849707559c80881e8" or u["authorization_effect"]!="NONE":raise RuntimeError("NATIVE_CONTRACT")
p=a["plasticity"]
print(json.dumps({"schema":"wsp.r22.original-source94-predictive-utility-receipt.v1",
 "observed_utc":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()),
 "source_adapter_sha256":a["adapter_sha256"],
 "candidate_sha256":"4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9",
 "job_sha256":"6aa613e66402422a3a3e8061d5d4b64543579e4823518dd39cccd2d39131b5a5",
 "actual_native_client_sha256":j["runtime_sha256"]["learn/laya_cell/native.py"],
 "configured_native_binary_sha256":a["native_binary_sha256"],
 "original_utility":u,"original_plasticity_status":{k:p.get(k) for k in ("native_source_sha","authorization_effect","status","selection_performed")},
 "objective":a["objective"],"measurement":a["measurement"],
 "pnl_reward_used":a["pnl_reward_used"],"pnl_note":a["pnl_note"],
 "automatic_cutover":a["automatic_cutover"],"broker_orders_sent":a["broker_orders_sent"],
 "native_binary_reinvoked":False,"native_binary_rehashed_now":False,"new_model_forwards":0,
 "new_optimizer_steps":0,"seconds":time.monotonic()-started},sort_keys=True,indent=2),flush=True)
