"""A pinned host schedule for two integer ranges, consumed by the native classifier."""
from contextlib import contextmanager
import ctypes as ct
from hashlib import sha256
from pathlib import Path
from shutil import which
import subprocess
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from . import price as p
from ..student_teacher_survey import device as old

HERE,np,t,check=p.HERE,old.np,p.t,old.check


@contextmanager
def compiled():
    compiler=Path(which("g++"))
    flags=["-std=c++17","-O3","-Wall","-Wextra","-Werror","-shared","-fPIC"]
    with TemporaryDirectory() as tmp:
        target=Path(tmp)/"round.so"
        subprocess.run([compiler,*flags,"receiver.cc","-o",target],cwd=HERE,check=True)
        meta=t.metadata(target.read_bytes())
        meta.update(flags=flags,compiler=sha256(compiler.read_bytes()).hexdigest(),
                    version=subprocess.check_output([compiler,"-dumpfullversion"]).decode().strip())
        dll=ct.CDLL(str(target))
        raw,num=ct.c_char_p,ct.c_int
        u8=np.ctypeslib.ndpointer(np.uint8,flags="C_CONTIGUOUS")
        u16=np.ctypeslib.ndpointer(np.uint16,flags="C_CONTIGUOUS")
        i32=np.ctypeslib.ndpointer(np.int32,flags="C_CONTIGUOUS,WRITEABLE")
        dll.key_for.argtypes=[num,num]
        dll.selected_history.argtypes=[raw,num,raw,num,num,u16,u8,u16,u8,u8,u8,num,num,num,ct.POINTER(ct.c_int64)]
        dll.evaluate_terms.argtypes=[raw,num,raw,num,num,u16,u8,i32]
        yield SimpleNamespace(historical=dll.selected_history,key_for=dll.key_for,terms=dll.evaluate_terms),meta


def roster(spec,payload,step):
    out={}
    digest=sha256()
    for n in (*p.g.N,p.VERSIONS[step][1]):
        for k in p.g.K:
            for delta in p.g.DROP:
                row=spec["records"][str(n)]["application"][str(k)][str(delta)]
                blob=p.encode(step,n,k,delta,row["cuts"],payload)
                digest.update(blob)
                out[n,k,delta]=blob
    check(digest.hexdigest()==spec["config"])
    return out


def terms(dll,packet,blob,fields):
    x,y=fields[2:4]
    check(x.shape==y.shape==(len(x),) and 0<len(x)<=8192 and len(x)%2==0)
    out=np.empty(len(x)//2,dtype=np.int32)
    check(dll.terms(packet,len(packet),blob,len(blob),len(out),x,y,out)==1)
    return out
