"""Verbatim previously observed numerical profile identity gate."""
from pathlib import Path
import os,platform,struct,sys
from common import need,identity
from limits import THREAD_KEYS

def numeric_profile(np,expected=None):
    from threadpoolctl import threadpool_info
    core=Path(np._core._multiarray_umath.__file__).resolve()
    pools=threadpool_info()
    need(0<len(pools)<=8,"bounded actual BLAS provider set")
    need(all(x.get("num_threads")==1 for x in pools),"actual BLAS single-thread")
    need(all(os.environ.get(k)=="1" for k in THREAD_KEYS),"all fixed thread variables")
    libraries={}
    for row in pools:
        p=Path(row["filepath"]).resolve()
        with p.open("rb") as f:ident=identity(f.read(64*1024*1024+1))
        need(ident["bytes"]<=64*1024*1024,"bounded BLAS image")
        need(p.name not in libraries or libraries[p.name]==ident,"no conflicting same-name numerical images")
        libraries[p.name]=ident
    with core.open("rb") as f:core_id=identity(f.read(64*1024*1024+1))
    need(core_id["bytes"]<=64*1024*1024,"bounded NumPy core")
    profile={"python":list(sys.version_info[:3]),"numpy":np.__version__,
      "byteorder":sys.byteorder,"pointer_bits":struct.calcsize("P")*8,
      "machine":platform.machine(),"numpy_core":core_id,"threadpool_images":libraries,
      "threadpool_apis":[{k:x.get(k) for k in ("user_api","internal_api","num_threads","version","architecture")} for x in pools],
      "thread_environment":{k:os.environ[k] for k in THREAD_KEYS},
      "affinity":sorted(os.sched_getaffinity(0))}
    if expected is not None:
        need(expected["kind"]=="root-observed-runtime-manifest" and expected["numerical_contract"]==profile,
             "exact prebound actual numerical runtime manifest")
    return profile

