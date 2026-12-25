"""Numerical package identity for an approximate LP; not an Actor migration."""
import ctypes,hashlib,importlib.util,os,platform,sys
from pathlib import Path

MODULES=('numpy._core._multiarray_umath','scipy.optimize._linprog',
         'scipy.optimize._linprog_highs','scipy.optimize._linprog_util',
         'scipy.optimize._highspy._core','scipy.optimize._highspy._highs_wrapper',
         'scipy.optimize._highspy._highs_options')
THREADS=('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS',
         'VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS','BLIS_NUM_THREADS')
def observe():
    import numpy,scipy
    modules={}
    for name in MODULES:
        p=Path(importlib.util.find_spec(name).origin);b=p.read_bytes()
        modules[name]={'path':str(p),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
    lib=ctypes.CDLL(None);lib.fegetround.restype=ctypes.c_int
    return {'python_executable':sys.executable,'python_version':sys.version,'byteorder':sys.byteorder,
        'machine':platform.machine(),'platform':platform.platform(),'numpy_version':numpy.__version__,
        'scipy_version':scipy.__version__,'module_pins':modules,
        'thread_environment':{name:os.environ.get(name) for name in THREADS},
        'cpu_affinity':sorted(os.sched_getaffinity(0)),'fenv_rounding_mode':lib.fegetround(),
        'scope':'Approximate multiplier-search platform only; exact rational final certificate is required. No assertion of equivalence to original Actor platform.'}
