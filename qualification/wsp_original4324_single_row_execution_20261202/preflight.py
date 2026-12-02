"""One zero-model Python/NumPy arithmetic and source identity preflight."""
from pathlib import Path
import ctypes
import hashlib
import json
import os
import platform
import struct
import sys
import time

CPU0=time.process_time()
WALL0=time.monotonic()

import numpy as np
import numpy._core._multiarray_umath as kernel


def file_identity(path):
    path=Path(path).resolve();raw=path.read_bytes()
    return {"path":str(path),"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}


def probes():
    assert ctypes.CDLL(None).fegetround()==0
    tiny=np.asarray([float.fromhex("0x1p-1022")],dtype="<f8")
    half=np.asarray([0.5],dtype="<f8")
    sub=np.multiply(tiny,half)
    assert int(sub.view("<u8")[0])==(1<<51)
    one=np.asarray([1.0],dtype="<f8");eps=np.asarray([2.0**-53],dtype="<f8")
    assert np.add(one,eps).tobytes()==one.tobytes()
    assert np.subtract(-one,eps).tobytes()==(-one).tobytes()
    assert np.nextafter(np.asarray([0.0],dtype="<f8"),np.inf).tobytes()==struct.pack("<Q",1)
    return {"fegetround":0,"gradual_subnormal_product_bits":f"{int(sub.view('<u8')[0]):016x}",
            "positive_negative_nearest_even_ties":True,"nextafter_positive_min_subnormal":True}


def main():
    destination=Path(sys.argv[1]);assert destination.is_absolute() and not destination.exists()
    thread_environment={name:os.environ.get(name) for name in
        ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS")}
    assert all(v=="1" for v in thread_environment.values())
    result={"schema":"hepta.original4324.single-row.python-arithmetic-environment.v1",
        "python_version":sys.version,"python_executable":file_identity(sys.executable),
        "numpy_version":np.__version__,"numpy_init":file_identity(np.__file__),
        "numpy_ufunc_kernel":file_identity(kernel.__file__),"ufunc_kernel_module":kernel.__name__,
        "npy_environment":{k:v for k,v in os.environ.items() if k.startswith("NPY_")},
        "thread_environment":thread_environment,"probes":probes(),
        "libc":list(platform.libc_ver()),"uname":list(platform.uname()),
        "new_model_calls":0,"new_private_data_reads":0,"neural_backend_qualified_by_this_probe":False,
        "scope":"Pins interpreter, NumPy package entry and compiled ufunc kernel; not every imported Python dependency. Runtime native numerical admission remains independent.",
        "cpu_seconds_before_serialization":time.process_time()-CPU0,
        "wall_seconds_before_serialization":time.monotonic()-WALL0}
    raw=(json.dumps(result,indent=2,sort_keys=True)+"\n").encode()
    with destination.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    print(json.dumps({"status":"PYTHON_ARRAY_ARITHMETIC_ENVIRONMENT_PINNED","bytes":len(raw),
        "sha256":hashlib.sha256(raw).hexdigest(),"python":sys.version.split()[0],
        "numpy":np.__version__,"new_model_calls":0}),flush=True)

if __name__=="__main__":main()

