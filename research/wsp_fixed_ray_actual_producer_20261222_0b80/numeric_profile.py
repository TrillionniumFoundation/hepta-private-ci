"""Bounded byte identity of the already-established original numerical producer."""
from pathlib import Path
import ctypes
import hashlib
import os
import platform
import stat
import sys
from input_io import need

THREADS = ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS',
           'NUMEXPR_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS', 'BLIS_NUM_THREADS')
READS = []


def file_pin(path, expected):
    path = Path(path)
    need(path.is_absolute() and not path.is_symlink(), 'absolute resolved numerical file')
    need(type(expected['bytes']) is int and 0 <= expected['bytes'] <= 64 << 20,
         'bounded expected numerical file')
    need(len(READS) < 32 and sum(x['bytes'] for x in READS) + expected['bytes'] <= 256 << 20,
         'whole numerical profile read budget')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_size == expected['bytes'],
             'exact regular numerical extent before reading')
        digest, left = hashlib.sha256(), before.st_size
        while left:
            raw = os.read(fd, min(left, 1 << 20))
            need(bool(raw), 'complete numerical bytes')
            digest.update(raw)
            left -= len(raw)
        after = os.fstat(fd)
        fields = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
        need(all(getattr(before, k) == getattr(after, k) for k in fields),
             'stable numerical descriptor')
    finally:
        os.close(fd)
    result = dict(bytes=before.st_size, sha256=digest.hexdigest())
    READS.append(dict(path=str(path), **result))
    need(result == expected, 'original complete numerical bytes identity')
    return result


def profile(np, expected):
    need(all(os.environ.get(k) == '1' for k in THREADS), 'all numerical threads fixed1')
    fd = os.open('/proc/self/maps', os.O_RDONLY | os.O_CLOEXEC)
    try:
        chunks, total = [], 0
        while True:
            part = os.read(fd, min(65536, (1 << 20) + 1 - total))
            if not part:
                break
            total += len(part)
            need(total <= 1 << 20, 'bounded complete process maps')
            chunks.append(part)
        raw = b''.join(chunks)
    finally:
        os.close(fd)
    libraries = sorted({line.split()[-1] for line in raw.decode().splitlines()
        if '/' in line and any(t in line for t in ('libblas', 'liblapack', 'openblas',
            'libm.so', 'libgomp', 'libgfortran', 'libquadmath'))})
    need(libraries == sorted(expected['loaded_libraries']), 'only original numerical libraries')
    providers = []
    for path in libraries:
        if 'libopenblas' not in Path(path).name:
            continue
        lib = ctypes.CDLL(path)
        threads = lib.openblas_get_num_threads
        threads.restype = ctypes.c_int
        config = lib.openblas_get_config
        config.restype = ctypes.c_char_p
        core = lib.openblas_get_corename
        core.restype = ctypes.c_char_p
        providers.append(dict(path=path, num_threads=threads(),
                              config=config().decode(), core=core().decode()))
    need(providers and all(x['num_threads'] == 1 for x in providers), 'loaded provider threads1')
    need(ctypes.CDLL(None).fegetround() == 0, 'FE_TONEAREST')
    gradual = float.fromhex('0x1p-1022')*.5 == float.fromhex('0x0.8p-1022')
    need(gradual, 'gradual-underflow representative')
    result = dict(python=sys.version,
        executable=file_pin(Path(sys.executable).resolve(), expected['executable']),
        numpy=np.__version__,
        numpy_core=file_pin(Path(np._core._multiarray_umath.__file__).resolve(), expected['numpy_core']),
        byteorder=sys.byteorder, machine=platform.machine(),
        loaded_libraries={p: file_pin(p, expected['loaded_libraries'][p]) for p in libraries},
        openblas=providers, thread_environment={k: os.environ[k] for k in THREADS},
        FE_TONEAREST=True, gradual_underflow_representative=gradual)
    need(result == expected, 'complete original numerical profile')
    return result
