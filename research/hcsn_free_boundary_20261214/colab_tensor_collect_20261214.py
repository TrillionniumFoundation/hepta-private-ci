import datetime,hashlib,json,re,subprocess,sys
from pathlib import Path
home=str(Path.home());launcher=Path.home()/".local/bin/hepta-compute"
rid="hcsn-contact-tensor-gpu-20261214-v1"
def clean(o):
 if isinstance(o,dict):return {k:("<redacted>" if re.search("token|secret|password|cookie|authorization|email|ssh_target",k,re.I) else clean(v)) for k,v in o.items()}
 if isinstance(o,list):return [clean(v) for v in o]
 if isinstance(o,str):return re.sub(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+[.][A-Za-z]{2,}","<email-redacted>",o.replace(home,"<worker-home>"))
 return o
def run(step,args,timeout):
 try:p=subprocess.run([str(launcher),*args],capture_output=True,text=True,timeout=timeout)
 except subprocess.TimeoutExpired as exc:
  print(json.dumps({"step":step,"observed_at_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"controller_error":"CLI_TIMEOUT","timeout_seconds":timeout,"argv":["hepta-compute",*args]}),flush=True)
  return None,{}
 try:out=json.loads(p.stdout)
 except ValueError:out={"parse_error":True}
 print(json.dumps({"step":step,"observed_at_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"argv":["hepta-compute",*args],"exit_code":p.returncode,"stdout_sha256":hashlib.sha256(p.stdout.encode()).hexdigest(),"stderr_sha256":hashlib.sha256(p.stderr.encode()).hexdigest(),"result":clean(out),"stderr":clean(p.stderr)},sort_keys=True),flush=True)
 return p.returncode,out
if hashlib.sha256(launcher.read_bytes()).hexdigest()!="66213676630370f9c65caec2d73aff3bc5083fe8ef6249939a9fea36a30cf4ef":raise SystemExit("LAUNCHER_CHANGED")
rc,record=run("pre-collect-inspect",["inspect","--request-id",rid],120)
q=record.get("result",{})
if rc is not None:
 if rc or not record.get("ok") or q.get("request_id")!=rid or q.get("digest")!="b4940b94c1b3525625d39174dcdf110c7aaf7259637cc8ca26fce8b39eef1015" or q.get("account")!="qiqian" or q.get("provider")!="colab" or q.get("intent",{}).get("source_sha256")!="242585d6e2c94042412045f1df39504619a95e089f56b2e2c4fddb451cec4a14":raise SystemExit("IDENTITY_MISMATCH")
 bind=q.get("receipts",{}).get("bind",{})
 if not bind.get("owned_runtime") or not bind.get("owned_kernel") or bind.get("profile_hash")!="581383077205ec500787126b247431c035ac2e8851f1a0671b493773e157fd2c":raise SystemExit("OWNERSHIP_NOT_CONFIRMED")
 if q.get("receipts",{}).get("run",{}).get("cloud_execution_stopped")!=True:raise SystemExit("RUN_NOT_TERMINAL")
# A read-only inspect timeout does not replay computation; collect acts on the
# exact original request whose successful terminal/ownership receipt was retained.
run("collect",["collect","--request-id",rid,"--max-bytes","65536"],180)
run("post-collect-inspect",["inspect","--request-id",rid],120)
