"""Fixed-shape joint switch receiver. Compare all first hits and final balances."""
from ctypes import CDLL,c_void_p,c_uint64,create_string_buffer
from hashlib import sha256
from pathlib import Path
import random
from statistics import median
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns as now

from .evidence import (RULES,Q,UNIT,CAP,LOCAL,FRAME,TASKS,CELLS,wire,decode,
                       decisions,check)
from .regenerate import frames
from .stream import LOC,dump

OUTPUT=struct.Struct("<14Q")
ABI=(c_void_p,c_uint64)*2
FLAGS=["-O3","-std=c11","-Wall","-Wextra","-Werror","-fPIC","-shared","-Wl,--build-id=none"]
EXPORT=(("gate",2672),)


def digest(raw):
    return sha256(raw).hexdigest()


def build(folder):
    from hepta.hia_agent_contract import installation_manifest
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program_native import build_program_machine
    from hia_online.rn64.ldl.check import EXPECTED
    check(sys.byteorder=="little" and installation_manifest()==EXPECTED)
    stats=dict(toolchain=EXPECTED,flags=FLAGS,
               cc=subprocess.check_output(["cc","--version"],text=True).splitlines()[0])
    t=now()
    subprocess.run(["cc",*FLAGS,"gate.c","-o",str(folder/"c.so")],check=True,cwd=LOC)
    times=dict(cc=now()-t)
    t=now()
    prog=assemble_program((LOC/"gate.hia").read_text())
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
        f=lib.gate
        f.argtypes,f.restype=ABI,c_uint64
        calls[name]=f
        if name=="c":
            driver=lib.series
            driver.argtypes=(c_void_p,c_void_p,c_uint64,c_void_p,c_uint64)
            driver.restype=c_uint64
        times["load_"+name]=now()-t
    check(built["artifact_sha256"]==stats["hia"]["digest"])
    return stats,times,calls,driver


def expected(raw):
    hits=decisions(raw)
    pooled=UNIT
    local=[UNIT]*CELLS
    for i,(q,u) in enumerate(decode(raw)):
        pooled=min(CAP,pooled*q//u)
        j=i%CELLS
        local[j]=min(LOCAL,local[j]*q//u)
    return OUTPUT.pack(*(hits[k] for k in RULES),pooled,*local)


def cases():
    rng=random.Random(10291)
    valid=[wire([row]*TASKS) for row in
           [(1,Q),(1,1),(Q-1,1),(Q-1,Q),(2,1),(3,1),(2,3)]]
    for _ in range(192):
        valid.append(wire([(rng.randrange(1,Q),rng.randrange(1,Q+1)) for _ in range(TASKS)]))
    for j in range(CELLS):
        valid.append(wire([(2,1) if i%CELLS==j else (1,1) for i in range(TASKS)]))
    return valid


def invalid():
    raw=wire([(Q-1,1)]*TASKS)
    size=OUTPUT.size
    for p,m in ((raw[:-1],size),(raw+b"A",size),(raw,size+1),(raw,size-1),(b"",0)):
        yield p,m,100
    for i in range(TASKS):
        slot,j=divmod(i,CELLS)
        for delta in [(slot^1,j,1,1),(slot,j^1,1,1),(slot,j,0,1),(slot,j,Q,1),
                      (slot,j,Q-1,0),(slot,j,1,Q+1),(slot,j,1,2**32-1),(slot,j,2**32-1,1)]:
            p=bytearray(raw)
            FRAME.pack_into(p,i*FRAME.size,*delta)
            yield bytes(p),size,101


def verify(calls,items):
    bad=list(invalid())
    for p,n,rc in bad:
        for f in calls.values():
            original=b"z"*113
            output=create_string_buffer(original,113)
            check(f(p,len(p),output,n)==rc and output.raw==original)
    good=cases()
    summary=[]
    for p in good+items:
        answer=expected(p)
        for f in calls.values():
            output=create_string_buffer(b"z"*113,113)
            check(f(p,len(p),output,112)==0 and output.raw==answer+b"z")
        summary.append(answer)
    return dict(invalid=len(bad),constructed=len(good),replayed=len(items),
                checked_bytes=digest(b"".join(summary))),b"".join(summary[len(good):])


def measure(driver,calls,items,answers):
    data=b"".join(items)
    output=create_string_buffer(len(answers))
    samples={name:[] for name in (*calls,"python")}
    repeat=64
    for j in range(12):
        for key in (list(calls) if j%2 else list(reversed(calls))):
            t=now()
            rc=driver(calls[key],data,len(items),output,repeat)
            ns=now()-t
            check(rc==0 and output.raw==answers)
            if j>=2:
                samples[key].append(ns/(repeat*len(items)))
        t=now()
        hits=[decisions(p) for p in items]
        ns=now()-t
        check(all(tuple(h.values())==r[:5] for h,r in zip(hits,OUTPUT.iter_unpack(answers),strict=True)))
        if j>=2:
            samples["python"].append(ns/len(items))
    return dict(native_repeats=repeat,ns_per_frame=samples,
                medians={k:median(v) for k,v in samples.items()})


def run(folder):
    items=frames(folder)
    with TemporaryDirectory() as tmp:
        build_ids,cost,calls,driver=build(Path(tmp))
        stats,answers=verify(calls,items)
        check(len(answers)==256*112)
        stats["build"]=build_ids
        stats["input"]=digest(b"".join(items))
        stats["output"]=digest(answers)
        stats["source"]={p:digest((LOC/p).read_bytes()) for p in
                         ["gate.hia","gate.c","receiver.py","regenerate.py","evidence.py","history.json"]}
        times=measure(driver,calls,items,answers)
        times["build_ns"]=cost
        dump(folder/"parity.json",stats)
        dump(folder/"speed.json",times)
        print(times["medians"],stats["output"])


if __name__=="__main__":
    run(Path(sys.argv[1]))
