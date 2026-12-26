"""Shadow control on one fixed report per device and independent T-based replay."""
from contextlib import contextmanager
import ctypes as ct
from pathlib import Path
from shutil import which
import struct
import subprocess
from tempfile import TemporaryDirectory

from . import choose as c
from ..student_teacher_likelihood import device as v

HERE,t,d,np,check=c.HERE,c.t,c.d,v.np,c.check
STATIC,HARD,MONITOR=0,1,2


def spec(n,kind,limit):
    check(n in (32,64) and kind in (STATIC,HARD,MONITOR))
    check((kind==STATIC)==(limit==0) and 0<=limit<=c.STEPS)
    check(kind!=HARD or limit<=n)
    return struct.pack("<HBB",limit,n,kind)


@contextmanager
def compiled():
    flags=["-std=c++17","-O3","-Wall","-Wextra","-Werror","-fPIC","-shared"]
    compiler=Path(which("g++"))
    with TemporaryDirectory() as folder:
        target=Path(folder)/"monitor.so"
        subprocess.run([compiler,*flags,"monitor.cc","-o",target],check=True,cwd=HERE)
        details=t.metadata(target.read_bytes())
        details.update(compiler=t.sha256(compiler.read_bytes()).hexdigest(),
                       version=subprocess.check_output([compiler,"-dumpfullversion"]).decode().strip(),flags=flags)
        kernel=ct.CDLL(str(target))
        data=ct.c_char_p
        num=ct.c_int
        vector=lambda dtype:np.ctypeslib.ndpointer(dtype,flags="C_CONTIGUOUS")
        u8=vector(np.uint8)
        kernel.validate.argtypes=[data,num,num]
        kernel.watch.argtypes=[data,num,num,data,num,vector(np.uint16),u8,u8,num,num,u8,u8]
        yield kernel,details


def apply(adapter,config,peers,tags,ready):
    check(peers.ndim==2 and peers.shape==tags.shape==ready.shape)
    check(type(config) is bytes and len(config)==4)
    n,z=tags.shape
    check(n%c.N==0 and 1<=n//c.N<1<<31 and 1<=z<=48)
    asked=np.empty((n,z),dtype=np.uint8)
    used=np.empty_like(asked)
    check(adapter.dll.watch(adapter.packet,len(adapter.packet),adapter.k,config,len(config),
                            peers,tags,ready,n//c.N,z,asked,used)==0)
    return asked,used


def reference(adapter,config,ids):
    limit,n,kind=struct.unpack("<HBB",config)
    check(config==spec(n,kind,limit))
    check(len(ids)%n==0)
    k=adapter.k
    jumps=struct.unpack_from("<"+"h"*t.a.N,adapter.packet)
    policy=adapter.packet[2*t.a.N:]
    result=np.zeros(len(ids),dtype=np.uint8)
    for start in range(0,len(ids),n):
        x=0
        for step in range(c.M+1):
            action=d.LOCAL if x< -k else d.USE if x>k else policy[step*(2*k+1)+x+k]
            if action!=d.ASK:
                break
            check(step<c.M)
            result[start+step]=d.ASK
            x+=jumps[ids[start+step]]
        if action==d.USE:
            # Track drawdown from the largest partial sum, including the initial zero.
            partial=peak=0
            for board in range(start+step,start+n):
                result[board]=d.USE
                if kind==HARD and board+1-start-step>=limit:
                    break
                if kind==MONITOR:
                    partial+=jumps[ids[board]]
                    peak=max(peak,partial)
                    if peak-partial>=limit:
                        break
        else:
            check(action==d.LOCAL)
    return result
