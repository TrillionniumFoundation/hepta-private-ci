"""Check FIFO execution against an explicit shift of the original virtual receiver."""
from contextlib import contextmanager
import ctypes as ct
from pathlib import Path
from shutil import which
import subprocess
from tempfile import TemporaryDirectory

from ..student_teacher_ambiguous import device as d

HERE=Path(__file__).parent
t,check,np=d.t,d.check,d.np


@contextmanager
def compiled():
    compiler=Path(which("g++"))
    flags=["-std=c++17","-O3","-Wall","-Wextra","-Werror","-shared","-fPIC"]
    with TemporaryDirectory() as tmp:
        target=Path(tmp)/"device.so"
        subprocess.run([compiler,*flags,"device.cc","-o",target],cwd=HERE,check=True)
        meta=t.metadata(target.read_bytes())
        meta.update(flags=flags,compiler=t.sha256(compiler.read_bytes()).hexdigest(),
                    version=subprocess.check_output([compiler,"-dumpfullversion"]).decode().strip())
        dll=ct.CDLL(str(target))
        data=ct.c_char_p
        num=ct.c_int
        vector=lambda dtype:np.ctypeslib.ndpointer(dtype,flags="C_CONTIGUOUS")
        u8=vector(np.uint8)
        dll.validate.argtypes=[data,num,num]
        dll.delayed.argtypes=[data,num,num,data,num,vector(np.uint16),u8,u8,num,num,u8,u8]
        yield dll,meta


def config(rule,width,lag):
    check(0<=lag<=6 and all(g[0] in (d.a.ONCE,d.a.WINDOW) for g in rule))
    check(all(j+1+(g[0]==d.a.WINDOW)+lag<=16 for j,g in enumerate(rule,1)))
    return d.spec(rule,width)+bytes([lag])


def apply(model,opts,ranks,tags,ready):
    check(type(opts) is bytes and 11<=len(opts)<=4+16*7)
    check(ranks.ndim==2 and ranks.shape==tags.shape==ready.shape)
    n,z=tags.shape
    check(n%64==0 and 1<=n//64<1<<31 and 1<=z<=48)
    needs=np.empty((n,z),dtype=np.uint8)
    actions=np.empty_like(needs)
    check(model.dll.delayed(model.packet,len(model.packet),model.k,opts,len(opts),ranks,tags,ready,
                            n//64,z,needs,actions)==0)
    return needs,actions


def reference(model,opts,ids):
    path=d.reference(model,opts[:-1],ids)
    lag=opts[-1]
    for group in path.reshape(-1,64):
        ticks=np.flatnonzero(group==2)
        if not len(ticks):
            continue
        first=int(ticks[0])
        check(first+lag<=16)
        group[first:first+lag]=5
        group[first+lag:first+lag+len(ticks)]=2
    return path
