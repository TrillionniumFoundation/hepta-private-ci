import ast,datetime,hashlib,json,re,subprocess,sys
from pathlib import Path
root=Path.home()/".local/state/hcsn-contact-qualification-20261214-v1"
root.mkdir(parents=True,exist_ok=True)
if root.is_symlink():raise SystemExit("STAGING_SYMLINK_REFUSED")
files=json.load(sys.stdin)
for name,content in files.items():
 if Path(name).name!=name:raise SystemExit("BAD_NAME")
 data=content.encode("utf-8")
 if name.endswith(".py"):ast.parse(content)
 target=root/name
 if target.exists():
  if target.is_symlink() or target.read_bytes()!=data:raise SystemExit("STAGING_IDENTITY_CONFLICT")
 else:
  with target.open("xb") as f:f.write(data)
 print(json.dumps({"step":"stage","name":name,"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}),flush=True)
launcher=Path.home()/".local/bin/hepta-compute"
if hashlib.sha256(launcher.read_bytes()).hexdigest()!="66213676630370f9c65caec2d73aff3bc5083fe8ef6249939a9fea36a30cf4ef":raise SystemExit("LAUNCHER_CHANGED")
source=root/"contact_tensor_gpu_qualification.py"
if hashlib.sha256(source.read_bytes()).hexdigest()!="242585d6e2c94042412045f1df39504619a95e089f56b2e2c4fddb451cec4a14":raise SystemExit("SCIENCE_SOURCE_CHANGED")
args=["plan","--provider","colab","--account","qiqian","--accelerator","T4","--timeout","300","--request-id","hcsn-contact-tensor-gpu-20261214-v1","--source",str(source),"--artifact","contact_tensor_gpu_result.json","--json"]
p=subprocess.run([str(launcher),*args],capture_output=True,text=True,timeout=180)
def clean(o):
 if isinstance(o,dict):return {k:("<redacted>" if re.search("token|secret|password|cookie|authorization|email",k,re.I) else clean(v)) for k,v in o.items()}
 if isinstance(o,list):return [clean(v) for v in o]
 if isinstance(o,str):return re.sub(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+[.][A-Za-z]{2,}","<email-redacted>",o.replace(str(Path.home()),"<worker-home>"))
 return o
try:out=json.loads(p.stdout)
except ValueError:out={"parse_error":True}
print(json.dumps({"step":"plan","at":datetime.datetime.now(datetime.timezone.utc).isoformat(),"argv":clean(["hepta-compute",*args]),"exit_code":p.returncode,"stdout_sha256":hashlib.sha256(p.stdout.encode()).hexdigest(),"stderr_sha256":hashlib.sha256(p.stderr.encode()).hexdigest(),"result":clean(out),"stderr":clean(p.stderr)},sort_keys=True),flush=True)
