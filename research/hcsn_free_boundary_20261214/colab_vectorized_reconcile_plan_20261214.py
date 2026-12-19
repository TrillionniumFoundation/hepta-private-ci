import datetime,hashlib,json,re,subprocess
from pathlib import Path
rid="hcsn-vectorized-contact-gpu-20261214-v1"
launcher=Path.home()/".local/bin/hepta-compute"
if hashlib.sha256(launcher.read_bytes()).hexdigest()!="66213676630370f9c65caec2d73aff3bc5083fe8ef6249939a9fea36a30cf4ef":raise SystemExit("LAUNCHER_CHANGED")
def clean(v):
 if isinstance(v,dict):return {k:("<redacted>" if re.search("token|secret|password|cookie|authorization|email|ssh_target",k,re.I) else clean(x)) for k,x in v.items()}
 if isinstance(v,list):return [clean(x) for x in v]
 if isinstance(v,str):
  v=v.replace(str(Path.home()),"<worker-home>")
  return re.sub(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+[.][A-Za-z]{2,}","<email-redacted>",v)
 return v
root=Path.home()/".local/state/hcsn-vectorized-qualification-20261214-v1"
source=root/"vectorized_gpu_qualification.py"
observation={"staging_directory_exists":root.exists(),"source_exists":source.exists(),"staging_symlink":root.is_symlink(),"source_symlink":source.is_symlink()}
if source.is_file() and not source.is_symlink():
 data=source.read_bytes();observation.update(source_bytes=len(data),source_sha256=hashlib.sha256(data).hexdigest())
print(json.dumps({"step":"original-staging-observation","result":observation}),flush=True)
args=["inspect","--request-id",rid]
p=subprocess.run([str(launcher),*args],capture_output=True,text=True,timeout=120)
try:out=json.loads(p.stdout)
except ValueError:out={"parse_error":True}
print(json.dumps({"step":"original-request-inspect","at":datetime.datetime.now(datetime.timezone.utc).isoformat(),"argv":["hepta-compute",*args],"exit_code":p.returncode,"stdout_sha256":hashlib.sha256(p.stdout.encode()).hexdigest(),"stderr_sha256":hashlib.sha256(p.stderr.encode()).hexdigest(),"result":clean(out),"stderr":clean(p.stderr)},sort_keys=True),flush=True)
