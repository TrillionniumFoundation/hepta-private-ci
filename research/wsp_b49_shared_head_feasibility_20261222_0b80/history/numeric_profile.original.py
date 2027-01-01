"""Original ROG producer profile, including loaded numerical library bytes."""
from pathlib import Path
import ctypes
import hashlib
import os
import platform
import sys
from export_inputs import need

THREADS = ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS',
           'NUMEXPR_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS', 'BLIS_NUM_THREADS')


def file_pin(path):
    digest, size = hashlib.sha256(), 0
    with Path(path).open('rb') as stream:
        for raw in iter(lambda: stream.read(1048576), b''):
            digest.update(raw)
            size += len(raw)
    return dict(bytes=size, sha256=digest.hexdigest())


def profile(np):
    need(all(os.environ.get(k) == '1' for k in THREADS), 'all numerical thread variables fixed1')
    libraries = sorted({line.split()[-1] for line in Path('/proc/self/maps').read_text().splitlines()
        if '/' in line and any(t in line for t in ('libblas', 'liblapack', 'openblas', 'libm.so',
                                                  'libgomp', 'libgfortran', 'libquadmath'))})
    providers = []
    for path in libraries:
        if 'libopenblas' not in Path(path).name:
            continue
        lib = ctypes.CDLL(path)
        threads = lib.openblas_get_num_threads; threads.restype = ctypes.c_int
        config = lib.openblas_get_config; config.restype = ctypes.c_char_p
        core = lib.openblas_get_corename; core.restype = ctypes.c_char_p
        providers.append(dict(path=path, num_threads=threads(), config=config().decode(), core=core().decode()))
    need(providers and all(x['num_threads'] == 1 for x in providers), 'actual loaded OpenBLAS one thread')
    need(ctypes.CDLL(None).fegetround() == 0, 'FE_TONEAREST')
    gradual = float.fromhex('0x1p-1022')*.5 == float.fromhex('0x0.8p-1022')
    need(gradual, 'gradual-underflow representative')
    return dict(python=sys.version, executable=file_pin(Path(sys.executable).resolve()), numpy=np.__version__,
                numpy_core=file_pin(Path(np._core._multiarray_umath.__file__).resolve()),
                byteorder=sys.byteorder, machine=platform.machine(),
                loaded_libraries={p: file_pin(p) for p in libraries}, openblas=providers,
                thread_environment={k: os.environ[k] for k in THREADS}, FE_TONEAREST=True,
                gradual_underflow_representative=gradual)
