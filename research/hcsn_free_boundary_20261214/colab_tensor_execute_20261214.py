import datetime,hashlib,json,re,subprocess,sys
from pathlib import Path
home=str(Path.home());launcher=Path.home()/".local/bin/hepta-compute"
rid="hcsn-contact-tensor-gpu-20261214-v1"
def clean(o):
 if isinstance(o,dict):return {k:("<redacted>" if re.search("token|secret|password|cookie|authorization|email|ssh_target",k,re.I) else clean(v)) for k,v in o.items()}
 if isinstance(o,list):return [clean(v) for v in o]
 if isinstance(o,str):
  o=o.replace(home,"<worker-home>")
  o=re.sub(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+[.][A-Za-z]{2,}","<email-redacted>",o)
  o=re.sub(r"https?://\S+\?\S+","<url-query-redacted>",o)
  return o
 return o
def run(step,args,timeout):
 p=subprocess.run([str(launcher),*args],capture_output=True,text=True,timeout=timeout)
 try:out=json.loads(p.stdout)
 except ValueError:out={"parse_error":True}
 print(json.dumps({"step":step,"observed_at_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"argv":["hepta-compute",*args],"exit_code":p.returncode,"stdout_sha256":hashlib.sha256(p.stdout.encode()).hexdigest(),"stderr_sha256":hashlib.sha256(p.stderr.encode()).hexdigest(),"result":clean(out),"stderr":clean(p.stderr)},sort_keys=True),flush=True)
 return p.returncode,out
if hashlib.sha256(launcher.read_bytes()).hexdigest()!="66213676630370f9c65caec2d73aff3bc5083fe8ef6249939a9fea36a30cf4ef":raise SystemExit("LAUNCHER_CHANGED")
rc,before=run("pre-execute-inspect",["inspect","--request-id",rid],80)
q=before.get("result",{})
if rc or not before.get("ok") or q.get("request_id")!=rid or q.get("account")!="qiqian" or q.get("provider")!="colab" or q.get("digest")!="b4940b94c1b3525625d39174dcdf110c7aaf7259637cc8ca26fce8b39eef1015" or q.get("intent",{}).get("source_sha256")!="242585d6e2c94042412045f1df39504619a95e089f56b2e2c4fddb451cec4a14":raise SystemExit("REQUEST_IDENTITY_NOT_CONFIRMED")
if q.get("state")!="PLANNED":raise SystemExit("FIRST_EXECUTION_REQUIRES_PLANNED_STATE")
run("execute",["execute","--request-id",rid],420)
run("post-execute-inspect",["inspect","--request-id",rid],80)
