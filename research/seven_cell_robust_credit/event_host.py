"""Load the test caller and compare three paths with the real HIA register."""
import ctypes as ct
from hashlib import sha256
from itertools import permutations
import json
from pathlib import Path
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from event_data import sample,inputs
from event_fusion import ACTIVE
from event_kernel import stream
from event_test import LOCK
from fused_step import Joined
from replay import read,HERE,digest,same

FLAGS=["-Wall","-Wextra","-std=c11","-O3","-Werror","-fPIC","-shared","-z","noexecstack"]
MODES=["separate","joined","arithmetic"]


def data(api,root):
    paths,values,states=[],[],[]
    same(digest(HERE/"event_lock.json"),LOCK,"policy lock")
    frozen=read("event_lock.json")["sources"]
    actual=read("event_score.json")["sources"]
    for key in inputs():
        x,_,_=sample(root,key,"test")
        for i,mode in enumerate(ACTIVE):
            choice=frozen[key]["choices"][mode]["option"]
            ref,proof=stream(api,x,*choice)
            same(proof,actual[key]["scores"][mode]["register"],"original returned sequence")
            paths.extend([len(x),i,*choice[1:]])
            values.extend(x)
            for entry in ref:
                states.extend(entry[:4])
    return paths,values,states


def triplets(times):
    summary={}
    for i,j in ((0,1),(2,1),(0,2)):
        pairs=[row[i]/row[j] for row in times]
        summary[MODES[i]+"_over_"+MODES[j]]=dict(median=median(pairs),faster=sum(q>1 for q in pairs),
                                                 min=min(pairs),max=max(pairs))
    return summary


def measure(function,api,raw):
    paths,values,states=raw
    n=len(values)
    tools=(ct.c_void_p*4)(*[ct.cast(f,ct.c_void_p).value for f in
                           (api.register,api.gate,api.temporal,api.joint)])
    jobs=(ct.c_int64*len(paths))(*paths)
    x=(ct.c_int32*n)(*values)
    expected=bytes((ct.c_int32*len(states))(*states))
    out=(ct.c_int32*len(states))()
    function.argtypes=[ct.c_void_p,ct.c_uint64,ct.c_void_p,ct.c_size_t,
                       ct.c_void_p,ct.c_size_t,ct.c_void_p]
    function.restype=ct.c_uint64
    def once(mode):
        ct.memset(out,0x77,len(expected))
        start=perf_counter_ns()
        count=function(tools,mode,jobs,len(paths)//4,x,n,out)
        duration=perf_counter_ns()-start
        same(count,n,"full path")
        same(bytes(out),expected,"every accepted state")
        return duration
    for mode in range(3):
        once(mode)
    order=list(permutations(range(3)))*4
    timed=[]
    for permutation in order:
        row=[0]*3
        for mode in permutation:
            row[mode]=once(mode)
        timed.append(row)
    return dict(steps=n,paths=len(paths)//4,observations=sha256(expected).hexdigest(),
                native_reference_calls=api.count[2],modes=MODES,order=order,times_ns=timed,
                median_ns=[median(v) for v in zip(*timed,strict=True)],comparisons=triplets(timed))


def main(root,reg,temporal,gate,joined,out):
    api=Joined(reg,temporal,gate,joined)
    try:
        raw=data(api,root)
        source=HERE/"event_host.c"
        with TemporaryDirectory() as temp:
            lib=Path(temp)/"caller.so"
            subprocess.run(["cc",*FLAGS,source,"-o",lib],check=True)
            handle=ct.CDLL(str(lib))
            report=measure(handle.evaluate_paths,api,raw)
            report.update(source=digest(source),script=digest(Path(__file__)),caller=digest(lib),flags=FLAGS,
                          tool=subprocess.check_output(["cc","-dumpfullversion"],text=True).strip())
        with out.open("x") as f:
            json.dump(report,f,indent=2,sort_keys=True)
            f.write("\n")
        print(report["steps"],report["median_ns"],report["comparisons"])
    finally:
        api.close()


if __name__=="__main__":
    main(*(Path(x).resolve() for x in sys.argv[1:]))
