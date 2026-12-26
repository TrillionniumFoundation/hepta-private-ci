"""One received report per charged slot. A distinct reference shifts each virtual segment."""
from contextlib import contextmanager
import ctypes as ct
from pathlib import Path
from shutil import which
import subprocess
from tempfile import TemporaryDirectory

from ..student_teacher_lag import device as prior

HERE=Path(__file__).parent
np,t,check=prior.np,prior.t,prior.check
MODES=("closed","unopened","retired")


@contextmanager
def compiled():
    compiler=Path(which("g++"))
    flags=["-std=c++17","-O3","-Wall","-Wextra","-Werror","-shared","-fPIC"]
    with TemporaryDirectory() as tmp:
        target=Path(tmp)/"recover.so"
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


def config(rule,width,mode="closed",second=None,next_width=477):
    check(mode in MODES and (mode=="closed")==(second is None))
    check(len(rule)<=13 and 1<=width<=477)
    cfg=bytes([MODES.index(mode)])+prior.d.spec(rule,width)
    if second is not None:
        check(1<=next_width<=477 and len(rule)+len(second)<=10)
        cfg+=prior.d.spec(second,next_width)
    return cfg


def apply(model,opts,ranks,tags,ready):
    check(type(opts) is bytes and 11<=len(opts)<=95)
    check(ranks.ndim==2 and ranks.shape==tags.shape==ready.shape)
    n,z=tags.shape
    check(n%64==0 and 1<=n//64<1<<31 and 1<=z<=48)
    needs=np.empty((n,z),dtype=np.uint8)
    actions=np.empty_like(needs)
    check(model.dll.recover(model.packet,len(model.packet),model.k,opts,len(opts),ranks,tags,ready,
                            n//64,z,needs,actions)==0)
    return needs,actions


def reference(model,opts,keys):
    mode=opts[0]
    boundary=4+7*opts[3]
    first=prior.reference(model,opts[1:boundary]+b"\x01",keys)
    if mode==0:
        return first
    for j,group in enumerate(first.reshape(-1,64)):
        # The request on the first post-cut slot was determined from the prefix.
        if group[32]!=0 or (mode==1 and (group[:32]==2).any()):
            continue
        suffix=list(keys[64*j+32:64*j+64])+[0]*32
        group[32:]=prior.reference(model,opts[boundary:]+b"\x01",suffix)[:32]
    return first
