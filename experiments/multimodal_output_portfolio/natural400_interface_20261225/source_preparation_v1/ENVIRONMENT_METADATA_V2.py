"""Read actual NumPy paths without importing NumPy; preserve discovery before checks."""
import hashlib,importlib.machinery,importlib.metadata,json,os,pathlib,platform,sys
def record(path):
    path=pathlib.Path(path).resolve(strict=True);h=hashlib.sha256();n=0
    with path.open("rb") as stream:
        while block:=stream.read(1<<20):h.update(block);n+=len(block)
    return {"path":str(path),"bytes":n,"sha256":h.hexdigest()}
if any(k=="numpy" or k.startswith("numpy.") for k in sys.modules):
    raise ValueError("NumPy already imported")
dist=importlib.metadata.distribution("numpy")
spec=importlib.machinery.PathFinder.find_spec("numpy",sys.path)
if spec is None or type(spec.origin) is not str:raise ValueError("No NumPy origin")
package=pathlib.Path(spec.origin).resolve(strict=True).parent
pre={"event":"metadata_before_binary_discovery","numpy_version":dist.version,
 "origin":spec.origin,"distribution_files":None if dist.files is None else len(dist.files),
 "python":record(sys.executable),"version":platform.python_version(),
 "runtime_job_id":os.environ.get("HEPTA_RUNTIME_JOB_ID"),"numpy_imported":False}
print(json.dumps(pre,sort_keys=True),flush=True)
files={"numpy/__init__.py":record(spec.origin)};seen=0
for sub in ("_core","core"):
    path=package/sub
    if not path.is_dir():continue
    for child in path.iterdir():
        seen+=1
        if seen>512:raise ValueError("Fixed two-directory filename bound")
        if child.name.startswith("_multiarray_umath.") and child.name.endswith(".so"):
            files["numpy/"+sub+"/"+child.name]=record(child)
libdir=package.parent/"numpy.libs"
if libdir.is_dir():
    for child in libdir.iterdir():
        seen+=1
        if seen>512:raise ValueError("Fixed filename bound")
        if child.is_file() and ".so" in child.name:
            files["numpy.libs/"+child.name]=record(child)
value={"schema":"hepta.natural400.environment-metadata.v2","python":record(sys.executable),
 "version":platform.python_version(),"implementation":platform.python_implementation(),
 "system":platform.system(),"machine":platform.machine(),"numpy_version":dist.version,
 "numpy_distribution_name":dist.metadata["Name"],"numpy_origin":spec.origin,
 "numpy_loader":type(spec.loader).__module__+"."+type(spec.loader).__name__,
 "dependency_files":files,"entries_examined":seen,"numpy_imported":False,
 "qvi_imported":False,"scientific_calls":0,"runtime_job_id":os.environ.get("HEPTA_RUNTIME_JOB_ID")}
print(json.dumps(value,sort_keys=True,indent=2),flush=True)
if not any("_multiarray_umath." in n for n in files):raise ValueError("No core extension")
if any(k=="numpy" or k.startswith("numpy.") for k in sys.modules):
    raise ValueError("Metadata query imported NumPy")
