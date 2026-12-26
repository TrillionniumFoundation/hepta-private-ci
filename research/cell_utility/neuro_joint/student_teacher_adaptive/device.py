"""A variable-length integer gate table. The release depends only on the first-hit clock."""
from contextlib import contextmanager
import ctypes as ct
from pathlib import Path
from shutil import which
import struct
import subprocess
from tempfile import TemporaryDirectory

from ..student_teacher_recheck import device as legacy

t,check,r,np=legacy.t,legacy.check,legacy.r,legacy.np
HERE=Path(__file__).parent
N,M=64,16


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
        dll.schedule.argtypes=[data,num,num,data,num,vector(np.uint16),u8,u8,num,num,u8,u8]
        yield dll,meta


def spec(radius,rule,cap,hard=False):
    bottom=2*radius+1
    check(1<=len(rule)<=M and 0<cap<=571 and (not hard or cap<=8))
    check(all(abs(v)<=bottom for v in rule) and (len(rule)<M or abs(rule[-1])==bottom))
    return struct.pack("<HB"+"h"*len(rule),cap+(32768 if hard else 0),len(rule),*rule)


def apply(model,opts,ranks,tags,ready):
    check(type(opts) is bytes and 5<=len(opts)<=3+M*2)
    check(ranks.ndim==2 and ranks.shape==tags.shape==ready.shape)
    n,z=tags.shape
    check(n%N==0 and 1<=n//N<1<<31 and 1<=z<=48)
    needs=np.empty((n,z),dtype=np.uint8)
    actions=np.empty_like(needs)
    check(model.dll.schedule(model.packet,len(model.packet),model.k,opts,len(opts),ranks,tags,ready,
                             n//N,z,needs,actions)==0)
    return needs,actions


def reference(model,cfg,keys):
    cap,m=struct.unpack_from("<HB",cfg)
    rule=struct.unpack_from("<"+"h"*m,cfg,3)
    hard=cap>=32768
    cap&=32767
    steps=struct.unpack_from("<"+"h"*t.a.N,model.packet)
    policy=model.packet[2*t.a.N:]
    width=model.k
    deny=2*width+1
    check(len(keys)%N==0)
    out=np.zeros(len(keys),dtype=np.uint8)
    for start in range(0,len(keys),N):
        x=0
        for j,h in enumerate(rule,1):
            out[start+j-1]=1
            x+=steps[keys[start+j-1]]
            action=0 if x< -width else 2 if x>width else policy[j*(2*width+1)+x+width]
            if action==0:
                break
            if action==1:
                continue
            if h==deny:
                break
            now=start+j
            if h!= -deny:
                out[now]=3
                if steps[keys[now]]<h:
                    break
                now+=1
            check(now<=start+M)
            peak=running=0
            for i in range(now,start+N):
                out[i]=2
                if hard and (i-now+1)>=cap:
                    break
                if not hard:
                    running+=steps[keys[i]]
                    peak=max(peak,running)
                    if peak-running>=cap:
                        break
            break
    return out
