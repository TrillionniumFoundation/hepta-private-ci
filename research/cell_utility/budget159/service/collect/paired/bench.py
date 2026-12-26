"""Check every prepared transition against both native implementations."""
from ctypes import CDLL,c_void_p,c_uint64,create_string_buffer
from pathlib import Path
from statistics import median
from struct import Struct
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns as now
from ..native.bench import FLAGS,ABI,check,digest,dump

LOC=Path(__file__).resolve().parent
EXPORT=(("paired",28),)
SHA="f0d5a98f739d82b748cbdd35552f4551a477cdb50c830501978af546e3988748"
IN=Struct("<5I")
OUT=Struct("<2I")
W=[[-27366108,3299502,33052644],[370659281,-52673833,-801424404],[3337449,-22815276,-49670376],[-63270639,363732556,662012174]]
L=10373491182
TAG=b"\x96"*8


def build(folder):
    from hepta.hia_agent_contract import installation_manifest
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program_native import build_program_machine
    from hia_online.rn64.ldl.check import EXPECTED
    check(sys.byteorder=="little" and installation_manifest()==EXPECTED)
    stats=dict(toolchain=EXPECTED,flags=FLAGS,
               cc=subprocess.check_output(["cc","--version"],text=True).splitlines()[0])
    t=now()
    subprocess.run(["cc",*FLAGS,"paired.c","-o",str(folder/"c.so")],check=True,cwd=LOC)
    times=dict(cc=now()-t)
    t=now()
    prog=assemble_program((LOC/"paired.hia").read_text())
    times["assemble"]=now()-t
    t=now()
    built=build_program_machine(prog,folder/"hia.so",linker="ld",foreign_buffer_exports=EXPORT)
    times["native"]=now()-t
    stats["core"]=prog.sha256
    calls={}
    for name in ("c","hia"):
        dest=folder/(name+".so")
        stats[name]=dict(digest=digest(dest.read_bytes()),size=dest.stat().st_size)
        t=now()
        lib=CDLL(str(dest))
        f=lib.paired
        f.argtypes,f.restype=ABI,c_uint64
        calls[name]=f
        if name=="c":
            driver=lib.series
            driver.argtypes=(c_void_p,c_void_p,c_uint64,c_uint64)
            driver.restype=c_uint64
        times["load_"+name]=now()-t
    check(built["artifact_sha256"]==stats["hia"]["digest"])
    return stats,times,calls,driver


def step(r):
    count=r[:3]
    if not 1<=sum(count)<=229035 or max(r[3:])>2:
        return None
    tests=[sum(a*b for a,b in zip(row,count,strict=True))>=L for row in W]
    return tuple(x if x!=1 else 2 if tests[2*j] else 0 if tests[2*j+1] else 1
                 for j,x in enumerate(r[3:]))


def edges():
    # Straddle all four thresholds. Include frozen states, over-wide totals and shape errors.
    for j,c in enumerate(W):
        for i,w in enumerate(c):
            if w<=0:
                continue
            for delta in range(-2,4):
                a=[0]*3
                a[i]=L//w+delta
                for left in range(3):
                    for right in range(3):
                        yield IN.pack(*a,left,right),8
    for row in ((0,0,0,0,0),(229035,0,0,2,2),(0,229036,0,1,0),
                (1,2,3,3,0),(3,2,1,1,3),(2**32-1,2**32-1,2,1,1)):
        yield IN.pack(*row),8
    for m,n in ((19,8),(21,8),(20,7),(20,9),(0,0)):
        yield bytes(m),n


def verify_edges(calls):
    counts={0:0,100:0,101:0}
    for src,n in edges():
        target=TAG
        if len(src)!=20 or n!=8:
            expected=100
        else:
            result=step(IN.unpack(src))
            expected=101 if result is None else 0
            if result is not None:
                target=OUT.pack(*result)
        counts[expected]+=1
        for f in calls.values():
            buf=create_string_buffer(TAG)
            check(f(src,len(src),buf,n)==expected and buf.raw==target+b"\0")
    return {str(k):v for k,v in counts.items()}


def run(trace,out):
    data=trace.read_bytes()
    check(digest(data)==SHA and len(data)%28==0)
    n=len(data)//28
    with TemporaryDirectory() as tmp:
        meta,clocks,calls,driver=build(Path(tmp))
        cases=verify_edges(calls)
        t=now()
        expected=[]
        for pos in range(0,len(data),28):
            r=step(IN.unpack_from(data,pos))
            check(r==OUT.unpack_from(data,pos+20))
            expected.append((data[pos:pos+20],data[pos+20:pos+28]))
        clocks["python_and_pack"]=now()-t
        repeats=8
        batch={}
        for name,f in calls.items():
            dst=create_string_buffer(8)
            t=now()
            for row,result in expected:
                check(not f(row,20,dst,8) and dst.raw==result)
            clocks["ffi_"+name]=now()-t
            check(not driver(f,data,n,1))
            batch[name]=[]
        for i in range(10):
            for name in (("c","hia") if i%2==0 else ("hia","c")):
                t=now()
                check(not driver(calls[name],data,n,repeats))
                batch[name].append(now()-t)
    dump(out/"parity.json",dict(source=SHA,frames=n,edges=cases,build=meta,production=False))
    times={k:median(v)/(n*repeats) for k,v in batch.items()}
    dump(out/"clocks.json",dict(frames=n,ns=clocks,loops=repeats,totals=batch,ns_each=times))
    print(n,cases,times,clocks,flush=True)


if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
