"""Eight disjoint eligibility classes. Wire-compatible with the existing recovery controls."""
from contextlib import contextmanager
import ctypes as ct
from pathlib import Path
from shutil import which
import subprocess
from tempfile import TemporaryDirectory

from ..student_teacher_lag import device as prior

HERE=Path(__file__).parent
np,t,check=prior.np,prior.t,prior.check
from ..student_teacher_recovery import device as baseline
from . import history


@contextmanager
def compiled():
    compiler=Path(which("g++"))
    flags=["-std=c++17","-O3","-Wall","-Wextra","-Werror","-shared","-fPIC"]
    with TemporaryDirectory() as tmp:
        target=Path(tmp)/"history.so"
        subprocess.run([compiler,*flags,"device.cc","-o",target],cwd=HERE,check=True)
        meta=t.metadata(target.read_bytes())
        meta.update(flags=flags,compiler=t.sha256(compiler.read_bytes()).hexdigest(),
                    version=subprocess.check_output([compiler,"-dumpfullversion"]).decode().strip())
        dll=ct.CDLL(str(target))
        data,num=ct.c_char_p,ct.c_int
        vector=lambda dtype:np.ctypeslib.ndpointer(dtype,flags="C_CONTIGUOUS")
        u8=vector(np.uint8)
        dll.validate.argtypes=[data,num,num]
        dll.recover.argtypes=[data,num,num,data,num,vector(np.uint16),u8,u8,num,num,u8,u8]
        yield dll,meta


def config(first,width,second,mask):
    check(type(mask)==int and 0<=mask<=255)
    if not mask:
        return baseline.config(first,width)
    mode="unopened" if mask==15 else "retired"
    original=baseline.config(first,width,mode,second)
    if mask in (15,255):
        return original
    return bytes([3])+original[1:]+bytes([mask])


def code(early):
    check(len(early)==32)
    last=[i+1 for i,x in enumerate(early) if x==2]
    return history.key(sum(x==1 for x in early),3 in early,4 in early,max(last,default=0))


def assemble(disabled,enabled,mask):
    check(disabled.ndim==1 and disabled.shape==enabled.shape and len(enabled)%64==0)
    out=disabled.copy().reshape(-1,64)
    active=enabled.reshape(-1,64)
    check(np.array_equal(out[:,:32],active[:,:32]))
    states=np.full(len(out),-1,dtype=np.int8)
    for i in np.flatnonzero(out[:,32]==0):
        branch=code(out[i,:32].tolist())
        states[i]=branch
        check(active[i,32]==1)
        if (mask>>branch)&1:
            out[i,32:]=active[i,32:]
    return out.reshape(-1),states


def reference(model,first,width,second,mask,keys):
    off=baseline.reference(model,config(first,width,second,0),keys)
    on=baseline.reference(model,config(first,width,second,255),keys)
    return assemble(off,on,mask)
