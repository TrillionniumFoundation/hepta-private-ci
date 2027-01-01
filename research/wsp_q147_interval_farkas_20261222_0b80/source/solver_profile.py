"""Code/library profile for the isolated solver, separate from the original head."""
from pathlib import Path
import ctypes
import hashlib
import os
import platform
import stat
import sys
from bounded_io import need

THREADS=('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS',
    'NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS')


def discover():
    paths={str(Path(sys.executable).resolve())}
    for name,module in list(sys.modules.items()):
        if name not in ('numpy','scipy') and not name.startswith(('numpy.','scipy.')):
            continue
        path=getattr(module,'__file__',None)
        if path:
            paths.add(str(Path(path).resolve()))
        cached=getattr(module,'__cached__',None)
        if cached and Path(cached).is_file():
            paths.add(str(Path(cached).resolve()))
    fd=os.open('/proc/self/maps',os.O_RDONLY|os.O_CLOEXEC)
    try:
        chunks=[];total=0
        while True:
            raw=os.read(fd,min(65536,(1<<20)+1-total))
            if not raw:break
            total+=len(raw);need(total<=1<<20,'bounded complete solver process maps');chunks.append(raw)
    finally:os.close(fd)
    for line in b''.join(chunks).decode().splitlines():
        part=line.split()[-1]
        if part.startswith('/') and ('.so' in Path(part).name):
            paths.add(str(Path(part).resolve()))
    need(len(paths)<=4096,'bounded numerical code/library identity set')
    return sorted(paths)


def capture(scope,budget,mandatory,expected=None):
    import numpy as np
    import scipy
    need(np.__version__=='2.3.5' and scipy.__version__=='1.16.3','fixed installed package versions')
    need(all(os.environ.get(k)=='1' for k in THREADS) and len(os.sched_getaffinity(0))==1,
        'fixed numerical environment and one allowed CPU')
    paths=discover()
    need(set(mandatory).issubset(paths),'all frozen critical solver source and extension files loaded')
    if expected is not None:
        need(paths==list(expected['files']),'same full qualified solver code/library path set')
    scope.reads.update(paths)
    files={};total=0
    for path in paths:
        budget();need(Path(path).is_absolute() and not Path(path).is_symlink(),'absolute regular resolved numerical file')
        fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
        try:
            before=os.fstat(fd)
            need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_size<=128<<20,
                'bounded solver code regular extent')
            total+=before.st_size;need(total<=512<<20,'whole numerical profile read cap')
            sha,left=hashlib.sha256(),before.st_size
            while left:
                budget();raw=os.read(fd,min(left,1<<20));need(bool(raw),'complete numerical byte identity')
                sha.update(raw);left-=len(raw)
            after=os.fstat(fd)
            need(all(getattr(before,k)==getattr(after,k) for k in
                ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')),'stable solver code descriptor')
        finally:os.close(fd)
        value=dict(bytes=before.st_size,sha256=sha.hexdigest());files[path]=value
        if path in mandatory:need(value==mandatory[path],'critical solver source/extension bytes')
    need(ctypes.CDLL(None).fegetround()==0,'solver profile FE_TONEAREST')
    value=dict(python=sys.version,python_executable=str(Path(sys.executable).resolve()),
        numpy=np.__version__,scipy=scipy.__version__,machine=platform.machine(),byteorder=sys.byteorder,
        files=files,read_bytes=total,thread_environment={k:os.environ[k] for k in THREADS},
        one_CPU_affinity=True,FE_TONEAREST=True,
        solver_native_thread_count_not_asserted=True)
    if expected is not None:need(value==expected,'entire qualified numerical solver profile unchanged')
    return value
