"""Compare stopping time and score once, carry only one bit into the second period."""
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
from ..student_teacher_reserve import mass
from . import generate as g


@contextmanager
def compiled():
    compiler=Path(which("g++"))
    flags=["-std=c++17","-O3","-Wall","-Wextra","-Werror","-shared","-fPIC"]
    with TemporaryDirectory() as tmp:
        target=Path(tmp)/"slope.so"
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


def config(first,width,second,theta,slope,k=mass.K):
    check(type(theta)==int and -3*k<=theta<=k and len(first)==7)
    original=baseline.config(first,width,"retired",second)
    return bytes([5])+original[1:]+g.pack(theta,slope)


def admission(model,initial,keys):
    weights=np.frombuffer(model.packet,dtype="<i2",count=20825)
    series=initial.reshape(-1,64)
    marks=np.asarray(keys).reshape(-1,64)
    stop=series[:,32]==0
    eligible=stop&~(series[:,:32]==3).any(axis=1)
    y=np.full(len(series),model.k+1,dtype=np.int32)
    stopped=np.zeros_like(y)
    for row in np.flatnonzero(eligible):
        hits=np.flatnonzero(series[row,:32]==1)
        check(1<=len(hits)<=7 and hits[0]==0 and hits[-1]==len(hits)-1)
        value=0
        for i in hits:
            value+=int(weights[marks[row,i]])
        check(-3*model.k<value<=model.k)
        y[row]=value
        stopped[row]=len(hits)
    return y,stopped


def combine(disabled,enabled,classes,theta,slope):
    y,stop=classes
    n=len(y)
    check(disabled.shape==enabled.shape==(64*n,))
    check(y.shape==stop.shape==(n,))
    choose=(stop>0)&(y<=theta+slope*(stop-4))
    switched=enabled.reshape(-1,64)
    off=disabled.reshape(-1,64)
    check(np.array_equal(switched[:,:32],off[:,:32]))
    check((switched[choose,32]==1).all() and (off[choose,32]==0).all())
    out=off.copy()
    out[choose,32:]=switched[choose,32:]
    return out.reshape(-1)
