"""Fresh-process post-exec memory and readiness for compressed full, rebuild and single-row modes."""
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns,process_time_ns
from math import comb
import ctypes
import json
import runpy
import sys

receiver=runpy.run_path("receiver.py")
np,check=receiver["np"],receiver["check"]


def rss():
    values={}
    for line in Path("/proc/self/status").read_text().splitlines():
        name,_,amount=line.partition(":")
        if name in ("VmHWM","VmRSS"):
            size,unit=amount.split()
            check(unit=="kB")
            values[name]=int(size)
    check(0<values["VmRSS"]<=values["VmHWM"])
    return values


def prepare(body,path,digest):
    check(sha256(path.read_bytes()).hexdigest()==digest)
    correction=receiver["load"](body[1728:],48*96)
    weights=np.empty((96,4),dtype=np.uint64)
    for j in range(96):
        tails=[int.from_bytes(body[i:i+6],"little") for i in range(18*j,18*j+18,6)]
        check(sum(tails)<=1<<48)
        weights[j]=[(1<<48)-sum(tails)]+tails
    check(weights[0,0]==1<<48 and weights[1:].min()>0)
    lib=ctypes.CDLL(str(path))
    ptr=lambda t:np.ctypeslib.ndpointer(t,flags="C_CONTIGUOUS")
    lib.create.argtypes=[ptr(np.uint64),ptr(np.uint64)]
    lib.create.restype=ctypes.c_void_p
    lib.read_rows.argtypes=[ctypes.c_void_p,ctypes.c_int,ptr(np.uint16),ptr(np.uint64),ptr(np.uint16),ptr(np.uint64)]
    lib.read_rows.restype=ctypes.c_int
    lib.release.argtypes=[ctypes.c_void_p]
    lib.release.restype=None
    context=lib.create(weights,np.empty(5,dtype=np.uint64))
    check(bool(context))
    return correction,lib,context


def main():
    check(sys.flags.isolated)
    mode,digest,library,code=sys.argv[1:]
    kind="PKM1" if mode=="direct" else "PKS1"
    before=rss()
    begin=perf_counter_ns(),process_time_ns()
    body=receiver["open_frame"](sys.stdin.buffer.read(),kind,digest)
    if mode=="point":
        correction,lib,context=prepare(body,Path(library),code)
        key=8748
        flags=47
        while flags>0 and comb(50-flags,3)<=key:
            flags-=1
        high=np.empty((1,96),dtype=np.uint64)
        shift=np.empty((1,96),dtype=np.uint16)
        check(lib.read_rows(context,1,np.array([key],dtype=np.uint16),high,shift,np.zeros(2,dtype=np.uint64))==0)
        values=np.ldexp(high.astype(np.longdouble),shift.astype(np.int32)-int(shift.max()))
        values/=values.max()
        values*=correction[flags]
        values/=values.max()
    elif mode=="direct":
        values=receiver["load"](body,19600*96)
    elif mode=="rebuild":
        values=receiver["recover"](body,Path(library),code)
    else:
        raise ValueError("unknown method")
    del body
    duration=dict(cpu=process_time_ns()-begin[1],wall=perf_counter_ns()-begin[0])
    timing=dict(before=before,ready=rss(),cost=duration)
    result=sha256(receiver["encode"](values)).digest()
    timing["after_verify"]=rss()
    if mode=="point":
        lib.release(context)
    print(json.dumps(timing,sort_keys=True),file=sys.stderr)
    sys.stdout.buffer.write(result)


if __name__=="__main__":
    main()
