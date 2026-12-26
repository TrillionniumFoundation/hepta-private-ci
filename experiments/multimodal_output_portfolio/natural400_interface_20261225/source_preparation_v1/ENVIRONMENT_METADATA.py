"""Read installed NumPy distribution/file identities without importing NumPy."""
import hashlib,importlib.machinery,importlib.metadata,json,os,pathlib,platform,sys
def record(path):
    path=pathlib.Path(path).resolve(strict=True)
    h=hashlib.sha256();n=0
    with path.open("rb") as stream:
        while block:=stream.read(1<<20):h.update(block);n+=len(block)
    return {"path":str(path),"bytes":n,"sha256":h.hexdigest()}
if any(k=="numpy" or k.startswith("numpy.") for k in sys.modules):
    raise ValueError("NumPy was already imported before metadata observation")
dist=importlib.metadata.distribution("numpy")
spec=importlib.machinery.PathFinder.find_spec("numpy",sys.path)
if spec is None or type(spec.origin) is not str:
    raise ValueError("No normal NumPy origin")
root=pathlib.Path(dist.locate_file("")).resolve(strict=True)
files={}
for item in dist.files or ():
    name=str(item)
    chosen=(name=="numpy/__init__.py"
        or (name.startswith("numpy/_core/_multiarray_umath.") and name.endswith(".so"))
        or (name.startswith("numpy.libs/") and ".so" in name)
        or (name.startswith("numpy-") and ".dist-info/" in name
            and name.rsplit("/",1)[-1] in ("METADATA","RECORD","WHEEL")))
    if chosen:
        path=pathlib.Path(dist.locate_file(item)).resolve(strict=True)
        if not path.is_relative_to(root):raise ValueError("Distribution selection escaped")
        files[name]=record(path)
if not any(n.startswith("numpy/_core/_multiarray_umath.") for n in files):
    raise ValueError("No exact core extension identified")
if pathlib.Path(spec.origin).resolve()!=pathlib.Path(files["numpy/__init__.py"]["path"]):
    raise ValueError("Normal import origin differs from distribution")
if any(k=="numpy" or k.startswith("numpy.") for k in sys.modules):
    raise ValueError("Metadata query imported NumPy")
value={"schema":"hepta.natural400.environment-metadata.v1",
 "python":record(sys.executable),"version":platform.python_version(),
 "implementation":platform.python_implementation(),"system":platform.system(),
 "machine":platform.machine(),"numpy_version":dist.version,
 "numpy_distribution_name":dist.metadata["Name"],"numpy_origin":spec.origin,
 "numpy_loader":type(spec.loader).__module__+"."+type(spec.loader).__name__,
 "numpy_distribution_root":str(root),"dependency_files":files,
 "numpy_imported":False,"qvi_imported":False,"scientific_calls":0,
 "runtime_job_id":os.environ.get("HEPTA_RUNTIME_JOB_ID")}
print(json.dumps(value,sort_keys=True,indent=2),flush=True)
