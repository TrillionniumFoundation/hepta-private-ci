"""Only the supervisor starts this child, once, after source verification."""
import ctypes
import importlib.machinery
import importlib.metadata
import json
import os
import pathlib
import platform
import resource
import runpy
import sys
import types

root, source, output, commit = sys.argv[1:]
root, source = pathlib.Path(root), pathlib.Path(source)
limits = {"status":"started","pid":os.getpid(),"numpy_already_loaded":"numpy" in sys.modules,
    "peak_rss_before_bytes":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024}
def save_limits():
    path=root/"RESOURCE_LIMITS.json"
    temporary=path.with_suffix(".json.new")
    temporary.write_text(json.dumps(limits,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    temporary.replace(path)

save_limits()
fegetround = None
try:
    if not sys.platform.startswith("linux"):
        raise RuntimeError("Frozen runner requires Linux")
    allowed=sorted(os.sched_getaffinity(0))
    limits["affinity_before"]=allowed
    if not allowed:
        raise RuntimeError("No admitted CPU")
    if limits["numpy_already_loaded"]:
        raise RuntimeError("NumPy was imported before the resource boundary")
    os.sched_setaffinity(0,{allowed[0]})
    resource.setrlimit(resource.RLIMIT_AS,(1<<30,1<<30))
    for name in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
        os.environ[name]="1"
    limits.update(affinity_actual=sorted(os.sched_getaffinity(0)),
        rlimit_as_actual=list(resource.getrlimit(resource.RLIMIT_AS)),
        set_before_numpy_import="numpy" not in sys.modules)
    if len(limits["affinity_actual"])!=1 or limits["rlimit_as_actual"]!=[1<<30,1<<30]:
        raise RuntimeError("The actual resource limits differ from the frozen contract")
    library=ctypes.CDLL("libm.so.6")
    fegetround=library.fegetround
    fegetround.argtypes=[]
    fegetround.restype=ctypes.c_int
    limits["rounding_mode_before"]=int(fegetround())
    limits["rounding_mode_required"]="glibc FE_TONEAREST (0); checked, never changed"
    limits["libc"]=list(platform.libc_ver())
    if limits["libc"][0]!="glibc":
        raise RuntimeError("This runner binds the glibc FE_TONEAREST convention")
    limits["float_info"]={name:getattr(sys.float_info,name)
        for name in ("radix","mant_dig","max_exp","min_exp","rounds")}
    if (limits["rounding_mode_before"]!=0 or sys.float_info.radix!=2
            or sys.float_info.mant_dig!=53 or sys.float_info.max_exp!=1024
            or sys.float_info.min_exp!=-1021):
        raise RuntimeError("Actual arithmetic is outside the declared binary64/rounding contract")
    limits["numpy_distribution_version"]=importlib.metadata.version("numpy")
    if limits["numpy_distribution_version"]!="2.3.5":
        raise RuntimeError("Frozen CTMC arithmetic requires NumPy 2.3.5")
    limits["status"]="completed"
    save_limits()
except BaseException as error:
    limits.update(status="failed",error_type=type(error).__name__,error=str(error))
    try:
        save_limits()
    except BaseException as recording_error:
        print("Resource receipt could not be saved: "+repr(recording_error),file=sys.stderr,flush=True)
    raise

# Pin namespace search paths to the materialized source. This imports no model.
sys.path.insert(0,str(source))
for name,path in (("tools",source/"tools"),("tools.hcsn",source/"tools"/"hcsn")):
    if name in sys.modules:
        raise RuntimeError("Unexpected preloaded project namespace: "+name)
    module=types.ModuleType(name)
    module.__package__=name
    module.__path__=[str(path)]
    module.__spec__=importlib.machinery.ModuleSpec(name,loader=None,is_package=True)
    module.__spec__.submodule_search_locations=[str(path)]
    sys.modules[name]=module
sys.argv=["qualify","--output-directory",output,"--source-commit",commit]
try:
    runpy.run_module("tools.hcsn.state_generator_20261230_r5.qualify",run_name="__main__")
finally:
    try:
        limits["rounding_mode_after"]=int(fegetround())
        limits["affinity_after"]=sorted(os.sched_getaffinity(0))
        limits["rlimit_as_after"]=list(resource.getrlimit(resource.RLIMIT_AS))
        module=sys.modules.get("numpy")
        limits["numpy_imported_version"]=getattr(module,"__version__",None)
        limits["peak_rss_after_bytes"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
        limits["post_status"]="completed"
    except BaseException as error:
        limits.update(post_status="failed",post_error_type=type(error).__name__,post_error=str(error))
    try:
        save_limits()
    except BaseException as error:
        print("Final resource receipt could not be saved: "+repr(error),file=sys.stderr,flush=True)
