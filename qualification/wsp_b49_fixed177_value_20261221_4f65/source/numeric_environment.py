"""Same actual CPU numerical environment for all arms, checked before and after."""
import ctypes, hashlib, os, platform, resource, sys
from pathlib import Path
from value_io import need, checked_file

THREAD_ENV=("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS",
            "VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS")
def rounding_check():
 lib=ctypes.CDLL(None);lib.fegetround.restype=ctypes.c_int
 need(lib.fegetround()==0,"x86 Linux FE_TONEAREST is unchanged")
def profile(np):
 import threadpoolctl
 rounding_check()
 pools=threadpoolctl.threadpool_info()
 need(pools and all(x["num_threads"]==1 for x in pools),"all actual native pools single threaded")
 need(len(list(Path("/proc/self/task").iterdir()))==1,"one actual process thread")
 need(platform.machine()=="x86_64" and platform.system()=="Linux" and sys.byteorder=="little","frozen numerical ABI")
 need(all(os.environ.get(k)=="1" for k in THREAD_ENV),"thread environment")
 return {"Python":sys.version,"Python_executable":str(Path(sys.executable).resolve()),
         "NumPy":np.__version__,"NumPy_module":str(Path(np.__file__).resolve()),
         "threadpoolctl_module":str(Path(threadpoolctl.__file__).resolve()),
         "native_pools":pools,"byteorder":sys.byteorder,"machine":platform.machine(),
         "thread_environment":{k:os.environ[k] for k in THREAD_ENV},"rounding_mode":0,"actual_threads":1}
def verify_limits(p):
 l=p["limits"]
 expected={resource.RLIMIT_CPU:tuple(l["CPU_soft_hard_seconds"]),resource.RLIMIT_AS:(l["address_space_bytes"],)*2,
           resource.RLIMIT_FSIZE:(l["file_bytes"],)*2,resource.RLIMIT_NOFILE:(64,64),resource.RLIMIT_CORE:(0,0)}
 need(all(resource.getrlimit(k)==v for k,v in expected.items()),"actual worker hard limits")
 need(sorted(os.sched_getaffinity(0))==l["CPU_affinity"] and os.getpriority(os.PRIO_PROCESS,0)==15,
      "actual affinity and nice")
 return {"rlimits":{str(k):list(v) for k,v in expected.items()},"affinity":l["CPU_affinity"],"nice":15}
def bind_profile(np,p):
 actual=profile(np)
 need(actual==p["numeric_profile"],"complete frozen recorded numeric profile")
 for pin in p["numeric_dependency_pins"]:checked_file(pin)
 return actual
