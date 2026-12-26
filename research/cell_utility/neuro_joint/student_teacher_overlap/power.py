"""Arbitrary precision polynomial product as an independent check on the sparse recurrence."""
from contextlib import contextmanager
import ctypes
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
from shutil import which
import subprocess
from tempfile import TemporaryDirectory

HERE=Path(__file__).parent
S=1<<63


def check(ok):
    if not ok:
        raise ArithmeticError("Polynomial enclosure failed")


@contextmanager
def compiled():
    compiler=Path(which("g++"))
    options=["-std=c++17","-O3","-shared","-fPIC","-Wall","-Wextra","-Werror"]
    links=["-lgmpxx","-lgmp"]
    with TemporaryDirectory() as root:
        target=Path(root)/"poly.so"
        subprocess.run([compiler,*options,"poly.cc",*links,"-o",target],cwd=HERE,check=True)
        lib=ctypes.CDLL(str(target))
        integer=ctypes.c_int
        cells=ctypes.POINTER(ctypes.c_uint64)
        kernel=lib.power_poly
        kernel.argtypes=[integer,cells,integer,cells]
        kernel.restype=integer
        meta=dict(version=subprocess.check_output([compiler,"-dumpfullversion"]).decode().strip(),
                  flags=options,links=links,compiler=sha256(compiler.read_bytes()).hexdigest(),
                  gmp=ctypes.c_char_p.in_dll(lib,"__gmp_version").value.decode(),
                  binary=sha256(target.read_bytes()).hexdigest(),size=target.stat().st_size)
        def apply(law,radius,n):
            field=ctypes.c_uint64*(2*radius+1)
            source=field()
            result=field()
            for k,weight in law.items():
                check(abs(k)<=radius and Q(0)<=weight<=Q(1))
                source[k+radius]=(weight*S)//1
            check(kernel(radius,source,n,result)==1)
            check(sum(result)<=S)
            return list(result)
        yield apply,meta
