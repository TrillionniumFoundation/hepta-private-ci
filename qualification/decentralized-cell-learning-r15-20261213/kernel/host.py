"""Build the HIA arbiters and an independent native host in a temporary directory."""
import ctypes as ct
import subprocess
from program import HERE,build,exchange,REJECT


def prepare(repo,tmp):
    functions,meta = build(repo,tmp)
    path = tmp/'host.so'
    subprocess.run(['g++','-std=c++17','-O3','-Wall','-Wextra','-Werror','-shared','-fPIC',
                    str(HERE/'verify.cpp'),'-o',str(path)],check=True)
    lib = ct.CDLL(str(path))
    ptr,word = ct.c_void_p,ct.c_uint32
    lib.plain.argtypes = [word]
    lib.plain.restype = word
    functions['cpp'] = lib.plain
    lib.audit.argtypes = [ptr,ptr,ptr]
    lib.audit.restype = ct.c_int
    for f in (lib.words,lib.triples):
        f.argtypes = [ptr,ptr,ptr,word,word]
        f.restype = None
    return functions,lib,meta


def exhaustive(fns,lib):
    for fn in fns.values():
        for size in (0,1,2,4,5,256):
            assert exchange(fn,bytes(size))==bytes([REJECT])
        assert exchange(fn,bytes([9*7,9*6,9*5]))==bytes([5])
        assert exchange(fn,bytes([9*3,9*3,9*7+1]))==bytes([7])
        assert exchange(fn,bytes([9*3+1,9*3,9*7+1]))==bytes([3])
    stats = (ct.c_uint64*6)()
    status = lib.audit(fns['divide'],fns['multiply'],stats)
    if status:
        raise AssertionError(f'native mismatch, stage {status}')
    assert stats[0]==sum(stats[1:4])==243**3
    assert stats[2]==27*26*25*3*sum(range(9)) and stats[3]==27*26*25*9
    assert stats[4]==256**3-243**3 and stats[5]==255*8**3
    return dict(zip(('valid','single_winner','two_tied','three_tied','reserved','high'),
                    list(stats),strict=True))
