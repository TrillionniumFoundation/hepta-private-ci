"""Repeat the three native callers from a compact, public decision stream."""
import ctypes as ct
import itertools
import json
from pathlib import Path
from statistics import median
import struct
import subprocess
import sys
import tempfile
import time

from pair_peer import LOCK,image,pin,check

HERE=Path(__file__).resolve().parent
SAMPLE="276755d43d184f934b3a442b353af389bb4a3340777d8206695de71c4c037c09"
STATES="1ace30261a0d9c280a16924126a7cc425c9ccd7a4d0c1845d977a927129c1718"
PINS={"register_variants.json":"1c4232874fe5fb308cde6420247a63e32b8e5eadad2967fdc50998f9ffa13ada",
      "event_fused.json":"c820c148c3e193d5a567e41d72807dee984589d256769d158c714bd89b7a4fa2",
      "pair_lock.json":LOCK,
      "event_kernel.json":"2272831ff31944ea588840a5e0d98630bf9db463a96c4e30aea022b72df7147a",
      "event_host.c":"ead40f752a85d4f51f43ec5fc73872ad99883cb24b474a8e42706feb10b103f2",
      "register_caller.c":"70c149fbaffd6eb173bbc25d0488b521df2dfaac0aff3a39f10f10d727ea7b65"}


def pack(root,dest):
    from event_data import inputs,sample
    from replay import read
    configs=read("event_lock.json")["sources"]
    buf=bytearray()
    for name in inputs():
        x=sample(root,name,"test")[0]
        plans=configs[name]["choices"]
        for i,k in enumerate(("every","periodic","event")):
            buf.extend(struct.pack("<4q",len(x),i,*plans[k]["option"][1:]))
        buf.extend(struct.pack(f"<{len(x)}i",*x))
    check(pin(buf)==SAMPLE,"workload")
    with dest.open("xb") as f:
        f.write(buf)


def arrays(data):
    check(pin(data)==SAMPLE,"samples")
    paths=bytearray()
    rows=bytearray()
    while data:
        n=struct.unpack_from("<q",data)[0]
        paths.extend(data[:96])
        rows.extend(data[96:96+4*n]*3)
        data=data[96+4*n:]
    check(len(paths)==36*32 and len(rows)==13509*4,"shape")
    return ct.create_string_buffer(bytes(paths)),ct.create_string_buffer(bytes(rows))


def report(times):
    ratios=[x[0]/x[2] for x in times]
    return dict(ns=times,medians=[median(a) for a in zip(*times,strict=True)],
                original_over_live=median(ratios),wins=sum(x>1 for x in ratios),
                met=median(ratios)>=1.1 and sum(x>1 for x in ratios)>=20)


def run(inputs,reg,direct,live,temporal,gate,fused):
    docs={}
    for key,d in PINS.items():
        raw=(HERE/key).read_bytes()
        check(pin(raw)==d,"pinned program")
        if key.endswith(".json"):
            docs[key]=json.loads(raw)
    jobs,x=arrays(inputs.read_bytes())
    variants=docs["register_variants.json"]["variants"]
    base=docs["pair_lock.json"]
    libs=[(reg,base["register"],"f0"),(direct,variants["direct"],"f0"),(live,variants["live"],"f0"),
          (gate,docs["event_kernel.json"]["artifacts"]["event_write"],"event_write"),
          (temporal,base["temporal"],"temporal_q24"),
          (fused,docs["event_fused.json"]["artifacts"]["event_step"],"event_step")]
    fds=[]
    functions=[image(path,item,fn,fds) for path,item,fn in libs]
    addr=[ct.cast(fn,ct.c_void_p).value for fn in functions]
    tools=[(ct.c_void_p*4)(reg_addr,*addr[3:]) for reg_addr in addr[:3]]
    with tempfile.TemporaryDirectory() as temp:
        caller=Path(temp)/"measure.so"
        subprocess.run(["cc","-Wall","-Wextra","-std=c11","-O3","-Werror","-fPIC","-shared",
                        "-z","noexecstack",HERE/"register_caller.c","-o",caller],check=True)
        binary=pin(caller.read_bytes())
        lib=ct.CDLL(str(caller))
    ptr,size=ct.c_void_p,ct.c_size_t
    full=lib.evaluate_paths
    full.argtypes=[ptr,ct.c_uint64,ptr,size,ptr,size,ptr]
    full.restype=size
    replay=lib.replay_register
    replay.argtypes=[ptr,ptr,size,ptr,ptr,size,ptr]
    replay.restype=size
    n=13509
    states=ct.create_string_buffer(n*16)
    check(full(tools[0],1,jobs,36,x,n,states)==n and pin(states.raw)==STATES,"reference")
    latest=b"".join(states.raw[i:i+4] for i in range(0,n*16,16))
    result=[ct.create_string_buffer(n*16),ct.create_string_buffer(n*4)]
    expected=[states.raw,latest]
    def once(k,i):
        fn=(full,replay)[k]
        args=(tools[i],1,jobs,36,x,n,result[0]) if k==0 else (tools[i],jobs,36,x,states,n,result[1])
        ct.memset(result[k],0x33,len(expected[k]))
        t=time.perf_counter_ns()
        count=fn(*args)
        dt=time.perf_counter_ns()-t
        check(count==n and result[k].raw==expected[k],"host outputs")
        return dt
    for i in range(3):
        once(0,i)
        once(1,i)
    order=list(itertools.permutations((0,1,2)))*4
    runs=[[],[]]
    for j,perm in enumerate(order):
        for k in [j%2,1-j%2]:
            times=[0]*3
            for i in perm:
                times[i]=once(k,i)
            runs[k].append(times)
    return dict(compiler=subprocess.check_output(["cc","-dumpfullversion"],text=True).strip(),
                source=pin(Path(__file__).read_bytes()),caller=binary,samples=SAMPLE,states=STATES,
                full=report(runs[0]),register=report(runs[1]),order=order,sealed=len(fds))


if __name__=="__main__":
    args=[Path(p).resolve() for p in sys.argv[2:]]
    if sys.argv[1]=="pack":
        pack(*args)
    elif sys.argv[1]=="run":
        print(json.dumps(run(*args),sort_keys=True))
    else:
        raise ValueError("expected pack or run")
