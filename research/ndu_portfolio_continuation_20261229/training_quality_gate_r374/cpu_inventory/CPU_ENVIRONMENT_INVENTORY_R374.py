"""Read installed CPU runtime identities without importing Torch or running a model."""
import ast, hashlib, importlib.metadata, json, os, pathlib, platform, resource, sys, sysconfig, time
resource.setrlimit(resource.RLIMIT_CPU, (8, 10))
resource.setrlimit(resource.RLIMIT_AS, (536870912, 536870912))
resource.setrlimit(resource.RLIMIT_FSIZE, (131072, 131072))
os.umask(0o077)
started = time.monotonic()
before = sorted(name for name in sys.modules if name == "torch" or name.startswith("torch."))
result = {"schema":"hepta.ndu.cpu-environment-inventory.v1","python":sys.version,
 "python_version":platform.python_version(),"executable":sys.executable,
 "SOABI":sysconfig.get_config_var("SOABI"),"machine":platform.machine(),
 "torch_module_names_before":before,"distribution_versions":{},"model_calls":0,
 "training_steps":0,"native_science_calls":0,"provider_calls_from_source":0,
 "permitted_training_environment_inferred":False}
for name in ("torch","numpy"):
 try:
  dist = importlib.metadata.distribution(name)
  result["distribution_versions"][name] = dist.version
  if name == "torch":
   path = pathlib.Path(dist.locate_file("torch/version.py"))
   fd = os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
   try:
    first=os.fstat(fd)
    if not 0 <= first.st_size <= 65536:
     raise ValueError("bounded installed Torch version source")
    data=os.read(fd,65537)
    last=os.fstat(fd)
    if (first.st_dev,first.st_ino,first.st_size,first.st_mtime_ns)!=(last.st_dev,last.st_ino,last.st_size,last.st_mtime_ns) or len(data)!=first.st_size:
     raise ValueError("version source changed")
   finally:
    os.close(fd)
   constants={}
   for node in ast.parse(data.decode("utf-8")).body:
    if isinstance(node,ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name) and node.targets[0].id in ("__version__","cuda","hip","git_version","debug"):
     try:
      constants[node.targets[0].id]=ast.literal_eval(node.value)
     except (ValueError,TypeError):
      constants[node.targets[0].id]={"literal_unresolved":True}
   result["torch_version_source"]={"path":str(path),"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),"text":data.decode("utf-8"),"literal_constants":constants}
 except importlib.metadata.PackageNotFoundError:
  result["distribution_versions"][name]=None
after=sorted(name for name in sys.modules if name=="torch" or name.startswith("torch."))
result["torch_module_names_after"]=after
result["new_torch_module_imports"]=sorted(set(after)-set(before))
if result["new_torch_module_imports"]:
 raise RuntimeError("inventory unexpectedly imported Torch")
result["elapsed_seconds"]=time.monotonic()-started
data=(json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
if len(data)>65536:
 raise ValueError("inventory artifact cap")
path=pathlib.Path("CPU_ENVIRONMENT.json")
with path.open("xb") as out:
 out.write(data);out.flush();os.fsync(out.fileno())
if path.read_bytes()!=data:
 raise IOError("inventory complete readback")
print(json.dumps({"complete":True,"artifact":path.name,"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),"python_version":result["python_version"],"distribution_versions":result["distribution_versions"],"new_torch_module_imports":result["new_torch_module_imports"],"model_calls":0},sort_keys=True))
