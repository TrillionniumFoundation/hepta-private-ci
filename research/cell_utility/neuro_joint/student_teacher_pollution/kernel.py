"""Portable test oracle and bindings for packed nonnegative transition kernels."""
from contextlib import contextmanager
import ctypes as ct
from hashlib import sha256
from pathlib import Path
from shutil import which
import subprocess
from tempfile import TemporaryDirectory

from ..student_teacher_duo import fit as f

HERE=Path(__file__).parent
S,N,M,check=f.S,f.N,f.M,f.check
K,L,D=535,571,10**10
WIDTH=2*K+1


@contextmanager
def compiled():
    flags=["-std=c++17","-O3","-Wall","-Wextra","-Werror","-fPIC","-shared"]
    link=["-lgmpxx","-lgmp"]
    compiler=Path(which("g++"))
    with TemporaryDirectory() as tmp:
        target=Path(tmp)/"worst.so"
        subprocess.run([compiler,*flags,"worst.cc",*link,"-o",target],cwd=HERE,check=True)
        library=ct.CDLL(str(target))
        kernel=library.maximize
        data=ct.c_char_p
        num=ct.c_int
        ptr=ct.c_void_p
        kernel.argtypes=[num,data,num,data,data,num,ct.c_uint64,ptr,num,ptr]
        kernel.restype=num
        version=ct.c_char_p.in_dll(library,"__gmp_version").value.decode("ascii")
        info=dict(compiler=sha256(compiler.read_bytes()).hexdigest(),flags=flags,link=link,gmp=version,
                  version=subprocess.check_output([compiler,"-dumpfullversion"]).decode().strip(),
                  binary=f.t.metadata(target.read_bytes()))
        yield kernel,info


def pack(row):
    check(len(row)==4*K+1 and min(row)>=0 and sum(row)<=S)
    return b"".join(j.to_bytes(16,"little") for j in row)


def run(kernel,policy,rows,duration,q):
    check(type(policy) is bytes and type(duration) is bool and type(q) is int and 0<=q<=D)
    left,right=rows
    check(len(left)==len(right)==16*(4*K+1))
    result=ct.create_string_buffer(16)
    n=(N-1)*L if duration else M*WIDTH
    witness=ct.create_string_buffer(n)
    check(kernel(int(duration),policy,len(policy),left,right,len(left),q,witness,n,result)==0)
    bits=witness.raw
    check(max(bits)<=1)
    return int.from_bytes(result.raw,"little"),bits
