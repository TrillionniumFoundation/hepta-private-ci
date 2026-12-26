"""Original ROG producer profile, including loaded numerical library bytes."""
from pathlib import Path
import ctypes
import hashlib
import os
import platform
import stat
import sys
from export_inputs import need

THREADS = ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS',
           'NUMEXPR_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS', 'BLIS_NUM_THREADS')
HASH_BYTES_CHARGED = HASH_BYTES_COMPLETED = MAP_BYTES_COMPLETED = 0


def file_pin(path):
    global HASH_BYTES_CHARGED,HASH_BYTES_COMPLETED
    path=Path(path).resolve();fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    digest=hashlib.sha256()
    try:
        before=os.fstat(fd);size=before.st_size
        need(stat.S_ISREG(before.st_mode) and 0<=size<=64<<20 and
             HASH_BYTES_CHARGED+size+1<=256<<20,'fixed runtime hash byte cap including EOF probe')
        HASH_BYTES_CHARGED+=size+1;left=size
        while left:
            raw=os.read(fd,min(left,1048576));HASH_BYTES_COMPLETED+=len(raw)
            need(bool(raw),'complete runtime bytes');digest.update(raw);left-=len(raw)
        probe=os.read(fd,1);HASH_BYTES_COMPLETED+=len(probe);need(not probe,'runtime extent grew')
        after=os.fstat(fd)
        need(all(getattr(before,k)==getattr(after,k) for k in
             ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')),'stable runtime hash fd')
    finally:os.close(fd)
    return dict(bytes=size,sha256=digest.hexdigest())


def maps_text():
    global MAP_BYTES_COMPLETED
    with Path('/proc/self/maps').open('rb') as stream:raw=stream.read((1<<20)+1)
    MAP_BYTES_COMPLETED+=len(raw)
    need(len(raw)<=1<<20,'one bounded maps read plus overlimit probe')
    return raw.decode('utf-8')


def profile(np):
    need(all(os.environ.get(k) == '1' for k in THREADS), 'all numerical thread variables fixed1')
    libraries = sorted({line.split()[-1] for line in maps_text().splitlines()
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
