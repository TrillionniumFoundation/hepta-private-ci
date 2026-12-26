"""Consume authorized ordered board summaries. The receiver never sees a scenario label."""
from contextlib import contextmanager
import ctypes as ct
from hashlib import sha256
from pathlib import Path
from shutil import which
import struct
import subprocess
from tempfile import TemporaryDirectory

from ..student_teacher_slope import device as d
from . import gate as g

HERE,check,np,t=g.HERE,d.check,d.np,d.t


@contextmanager
def compiled():
    compiler=Path(which("g++"))
    flags=["-std=c++17","-O3","-Wall","-Wextra","-Werror","-shared","-fPIC"]
    with TemporaryDirectory() as tmp:
        target=Path(tmp)/"survey.so"
        subprocess.run([compiler,*flags,"receiver.cc","-o",target],cwd=HERE,check=True)
        meta=t.metadata(target.read_bytes())
        meta.update(flags=flags,compiler=sha256(compiler.read_bytes()).hexdigest(),
                    version=subprocess.check_output([compiler,"-dumpfullversion"]).decode().strip())
        dll=ct.CDLL(str(target))
        raw,num=ct.c_char_p,ct.c_int
        u8=np.ctypeslib.ndpointer(np.uint8,flags="C_CONTIGUOUS")
        u16=np.ctypeslib.ndpointer(np.uint16,flags="C_CONTIGUOUS")
        dll.key_for.argtypes=[num,num]
        dll.validate.argtypes=[raw,num,num]
        dll.recover.argtypes=[raw,num,num,raw,num,u16,u8,u8,num,num,u8,u8]
        dll.historical.argtypes=[raw,num,raw,num,num,u16,u8,u16,u8,u8,u8,num,num,num,ct.POINTER(ct.c_int64)]
        yield dll,meta


def observation(ranks,tags):
    check(len(ranks)==len(tags) and len(tags)%2==0)
    count=len(ranks)
    return [np.arange(count,dtype=np.uint16)//2,np.tile(np.array([32,33],np.uint8),count//2),
            np.array(ranks,np.uint16),np.array(tags,np.uint8),np.ones(count,np.uint8),np.ones(count,np.uint8)]


def encode(kind,n,k,drop,table,packet):
    a,b=table
    body=struct.pack("<BBHIqq",6 if kind=="calibrated" else 7,drop,n,k,a,b)
    return body+packet if kind=="calibrated" else body


def apply(dll,packet,cfg,fields,k,drop,same=1):
    check(type(cfg)==type(packet)==bytes and type(k)==type(drop)==type(same)==int)
    check(0<k<=16384 and -1<=drop<=100 and same in (0,1))
    check(len(fields)==6 and all(v.shape==(len(fields[0]),) for v in fields) and len(fields[0])<=8192)
    total=ct.c_int64()
    value=dll.historical(packet,len(packet),cfg,len(cfg),len(fields[0]),*fields,k,drop,same,ct.byref(total))
    check(value in (0,75,90))
    return value,total.value


def policy(value):
    item=d.mass.h.prior.picks()["exact"]
    args=item["first"],471
    if value==0:
        return d.baseline.config(*args)
    check(value in (75,90))
    theta,slope=(-454,6) if value==75 else (-286,0)
    return d.config(*args,item["second"],theta,slope)


def roster(record,packet,kind):
    # Rebuild the immutable roster for this version before admitting any input.
    check(kind in g.VERSION and record["files"]==g.identity())
    data=record["records"][kind]
    result={}
    digest=sha256()
    for n in g.N:
        for k in g.K:
            for shift in g.DROP:
                cuts=data["prices"][str(n)]["application"][str(k)][str(shift)]["cuts"]
                blob=encode(kind,n,k,shift,cuts,packet)
                check(len(blob)==data["bytes"])
                digest.update(blob)
                result[n,k,shift]=blob
    check(digest.hexdigest()==data["configuration"])
    return result


def recommend(dll,packet,roster_,settings,wire,fields,worst,confirmed):
    # No approval for future cooperation follows from this shadow result.
    if settings not in roster_ or wire!=roster_[settings] or confirmed is not True:
        return 0,0
    n,k,drop=settings
    if len(fields)!=6 or any(v.shape!=(2*n,) for v in fields):
        return 0,0
    if type(worst)!=int or not 0<=worst<=drop:
        return 0,0
    return apply(dll,packet,wire,fields,k,worst)
