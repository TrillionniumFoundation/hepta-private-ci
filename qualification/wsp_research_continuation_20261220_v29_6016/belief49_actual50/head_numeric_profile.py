"""Observed new saved-H head profile; no adoption of the historical image."""
import ctypes,hashlib,os,platform,struct,sys
from pathlib import Path
from threadpoolctl import threadpool_info
THREAD_KEYS=("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS")
class RoundingGuard:
    def __init__(self):
        if platform.system()!="Linux" or platform.machine()!="x86_64":raise RuntimeError("declared Linux x86_64 ABI required")
        self.lib=ctypes.CDLL("libm.so.6");self.fn=self.lib.fegetround;self.fn.argtypes=[];self.fn.restype=ctypes.c_int
        self.check()
    def check(self):
        actual=int(self.fn())
        if actual!=0:raise RuntimeError("active fenv must equal Linux x86_64 FE_TONEAREST=0")
        return actual
def identity(path):
    p=Path(path).resolve()
    if p.stat().st_size>64*1024*1024:raise RuntimeError("bounded numerical image")
    b=p.read_bytes()
    if len(b)>64*1024*1024:raise RuntimeError("bounded numerical image")
    return {"path":str(p),"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def observe(np,guard):
    if not (sys.float_info.mant_dig==53 and sys.float_info.max_exp==1024 and struct.calcsize("d")==8 and
            np.dtype("float64").itemsize==8 and float(np.finfo(np.float64).eps)==2.0**-52):raise RuntimeError("binary64 format")
    if any(os.environ.get(k)!="1" for k in THREAD_KEYS):raise RuntimeError("single-thread environment")
    pools=threadpool_info()
    if not pools or any(p.get("num_threads")!=1 for p in pools):raise RuntimeError("actual BLAS thread count")
    mapped=[]
    for line in Path("/proc/self/maps").read_text().splitlines():
        fields=line.split()
        if len(fields)>=6 and fields[-1].startswith("/") and ("libm.so" in fields[-1] or "libc.so" in fields[-1] or "libpython" in fields[-1]):mapped.append(fields[-1])
    mapped=sorted(set(mapped))
    if not any("libm.so" in p for p in mapped):raise RuntimeError("actual libm image not identified")
    return {"schema":"current-saved-H-head-observed-numerical-profile-v1","python":sys.version,
        "numpy":np.__version__,"numpy_error_policy":np.geterr(),"python_implementation":platform.python_implementation(),"system":platform.system(),"machine":platform.machine(),
        "byteorder":sys.byteorder,"binary64_format_pass":True,"active_fegetround":guard.check(),"FE_TONEAREST":0,
        "active_rounding_verified":True,"rounding_abi":"Linux x86_64 fenv; libc/libm images bound below",
        "float_info_compile_time_rounds_not_sufficient":sys.float_info.rounds,
        "numpy_core":identity((np._core if hasattr(np,"_core") else np.core)._multiarray_umath.__file__),
        "threadpool_images":[{**p,"image":identity(p["filepath"])} for p in pools],
        "c_runtime_images":[identity(p) for p in mapped],"thread_env":{k:os.environ[k] for k in THREAD_KEYS},
        "affinity":sorted(os.sched_getaffinity(0)),"single_thread_not_single_physical_core_claim":True,
        "python_executable":identity(sys.executable)}

