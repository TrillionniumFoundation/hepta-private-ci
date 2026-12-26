"""Cross-check the seven-byte options on all individual devices and aggregate T values."""
from contextlib import contextmanager
import ctypes as ct
from pathlib import Path
from shutil import which
import struct
import subprocess
from tempfile import TemporaryDirectory

from . import fit as f
from ..student_teacher_duo import receiver as r

HERE,t,check,d,k,np=f.HERE,f.t,f.check,f.f.d,f.k,r.np
VERIFY=3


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
        dll.confirm.argtypes=[data,num,num,data,num,vector(np.uint16),u8,u8,num,num,u8,u8]
        yield dll,meta


def spec(radius,timeout,threshold,width,hard=False):
    guard=threshold is not None
    check(1<=timeout<=k.M-int(guard))
    h=threshold if guard else 0
    check(-2*radius<=h<=2*radius and 1<=width<=k.L and (not hard or width<=8))
    return struct.pack("<HHBBB",width,h+2*radius,timeout,int(guard),int(hard))


def apply(model,opts,ranks,tags,ready):
    check(type(opts) is bytes and len(opts)==7)
    check(ranks.ndim==2 and ranks.shape==tags.shape==ready.shape)
    n,z=tags.shape
    check(n%k.N==0 and 1<=n//k.N<1<<31 and 1<=z<=48)
    needs=np.empty((n,z),dtype=np.uint8)
    actions=np.empty_like(needs)
    check(model.dll.confirm(model.packet,len(model.packet),model.k,opts,len(opts),ranks,tags,ready,
                            n//k.N,z,needs,actions)==0)
    return needs,actions


def reference(model,opts,keys):
    cap,v,m,extra,hard=struct.unpack("<HHBBB",opts)
    steps=struct.unpack_from("<"+"h"*t.a.N,model.packet)
    policy=model.packet[2*t.a.N:]
    width=model.k
    check(len(keys)%k.N==0)
    commands=np.zeros(len(keys),dtype=np.uint8)
    for start in range(0,len(keys),k.N):
        end=start+k.N
        x=0
        for j in range(m+1):
            mode=d.LOCAL if x < -width else d.USE if x>width else policy[j*(2*width+1)+x+width]
            if mode!=d.ASK or j==m:
                break
            commands[start+j]=d.ASK
            x+=steps[keys[start+j]]
        if mode!=d.USE:
            continue
        now=start+j
        if extra:
            commands[now]=VERIFY
            if steps[keys[now]]<v-2*width:
                continue
            now+=1
        check(now<=start+k.M)
        peak=partial=0
        for j in range(now,end):
            commands[j]=d.USE
            if hard:
                if j-now+1>=cap:
                    break
            else:
                partial+=steps[keys[j]]
                peak=max(peak,partial)
                if peak-partial>=cap:
                    break
    return commands
