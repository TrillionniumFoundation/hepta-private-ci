import datetime,hashlib,json,re,subprocess
from pathlib import Path
launcher=Path.home()/".local/bin/hepta-compute"
if hashlib.sha256(launcher.read_bytes()).hexdigest()!="66213676630370f9c65caec2d73aff3bc5083fe8ef6249939a9fea36a30cf4ef":raise SystemExit("LAUNCHER_CHANGED")
def clean(o):
 if isinstance(o,dict):return {k:("<redacted>" if re.search("token|secret|password|cookie|authorization|email|ssh_target",k,re.I) else clean(v)) for k,v in o.items()}
 if isinstance(o,list):return [clean(v) for v in o]
 if isinstance(o,str):return re.sub(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+[.][A-Za-z]{2,}","<email-redacted>",o.replace(str(Path.home()),"<worker-home>"))
 return o
commands=[("inspect-new-request",["inspect","--request-id","hcsn-polynomial-tensor-gpu-20261214-v1"]),("one-readiness-followup",["evaluate","--provider","colab","--account","qiqian","--accelerator","T4","--timeout","300","--json"])]
for step,args in commands:
 p=subprocess.run([str(launcher),*args],capture_output=True,text=True,timeout=130)
 try:out=json.loads(p.stdout)
 except ValueError:out={"parse_error":True}
 print(json.dumps({"step":step,"at":datetime.datetime.now(datetime.timezone.utc).isoformat(),"argv":["hepta-compute",*args],"exit_code":p.returncode,"stdout_sha256":hashlib.sha256(p.stdout.encode()).hexdigest(),"stderr_sha256":hashlib.sha256(p.stderr.encode()).hexdigest(),"result":clean(out),"stderr":clean(p.stderr)},sort_keys=True),flush=True)
