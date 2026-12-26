"""Two-stage confirmation on per-device ranks and own tags, with an independent total-T reference."""
from contextlib import contextmanager
import ctypes as ct
from pathlib import Path
from shutil import which
import struct
import subprocess
from tempfile import TemporaryDirectory

from . import gates as a
from ..student_teacher_adaptive import device as d

t,check,r,np,HERE=a.t,a.check,d.r,d.np,a.HERE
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
        dll.two_steps.argtypes=[data,num,num,data,num,vector(np.uint16),u8,u8,num,num,u8,u8]
        yield dll,meta


def spec(rule,cap):
    check(1<=len(rule)<=M and 0<cap<=571)
    check(all(a.limit(a.Gate(*g),i) for i,g in enumerate(rule,1)))
    return struct.pack("<HB",cap,len(rule))+b"".join(struct.pack("<Bhhh",*g) for g in rule)


def apply(model,opts,ranks,tags,ready):
    check(type(opts) is bytes and 10<=len(opts)<=3+M*7)
    check(ranks.ndim==2 and ranks.shape==tags.shape==ready.shape)
    n,z=tags.shape
    check(n%N==0 and 1<=n//N<1<<31 and 1<=z<=48)
    needs=np.empty((n,z),dtype=np.uint8)
    actions=np.empty_like(needs)
    check(model.dll.two_steps(model.packet,len(model.packet),model.k,opts,len(opts),ranks,tags,ready,
                              n//N,z,needs,actions)==0)
    return needs,actions


def reference(model,cfg,keys):
    cap,m=struct.unpack_from("<HB",cfg)
    rule=list(struct.iter_unpack("<Bhhh",cfg[3:]))
    check(len(rule)==m)
    steps=struct.unpack_from("<"+"h"*t.a.N,model.packet)
    policy=model.packet[2*t.a.N:]
    width=model.k
    check(len(keys)%N==0)
    out=np.zeros(len(keys),dtype=np.uint8)
    for start in range(0,len(keys),N):
        x=0
        for j,(mode,h,low,high) in enumerate(rule,1):
            out[start+j-1]=1
            x+=steps[keys[start+j-1]]
            action=0 if x< -width else 2 if x>width else policy[j*(2*width+1)+x+width]
            if action==0:
                break
            if action==1:
                continue
            if mode==a.NO:
                break
            now=start+j
            if mode>=a.ONCE:
                out[now]=3
                first=steps[keys[now]]
                now+=1
                if mode==a.TWICE or (mode>=a.WINDOW and low<=first<high):
                    out[now]=4
                    score=first+(0 if mode==a.WAIT else steps[keys[now]])
                    now+=1
                    if score<h:
                        break
                elif first<(h if mode==a.ONCE else high):
                    break
            check(now<=start+M)
            peak=running=0
            for i in range(now,start+N):
                out[i]=2
                running+=steps[keys[i]]
                peak=max(peak,running)
                if peak-running>=cap:
                    break
            break
    return out
