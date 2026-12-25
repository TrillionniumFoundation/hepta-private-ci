"""Three pinned HIA register builds, one stream and one matching native caller."""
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

from event_host import FLAGS,data
from event_kernel import H,Pair
from fused_step import Joined
from pair_peer import image
from replay import HERE,read,same,digest

PIN="1c4232874fe5fb308cde6420247a63e32b8e5eadad2967fdc50998f9ffa13ada"
ORDER=("original","direct","live")


def frames(api):
    pair=Pair(api)
    for v in (0,-H,H,-1,1,0):
        same(pair.advance(True,v),v,"write")
        pair.call(0,2)
        pair.call(1,2)
        same(pair.advance(False,0),v,"held")
        for i in (0,1):
            pair.call(i,4)
            same(pair.call(i,3),0,"absent")
        pair.first=pair.latest=None
    return pair.history.hexdigest()


def qualify(api,root,build):
    same(digest(build/"variants.json"),PIN,"variant pin")
    same(digest(HERE/"register_variants.json"),PIN,"record")
    info=read("register_variants.json")["variants"]
    same(info["live"]["source"],digest(HERE/"register_live.hepta"),"candidate source")
    calls=[]
    funcs=[api.register]
    for key in ORDER[1:]:
        module=image(build/key/"register.so",info[key],"f0",api.fds)
        module.argtypes=api.register.argtypes
        funcs.append(module)
    original=extra=None
    for fn in funcs:
        api.register=fn
        api.count[:]=[0]*4
        corpus=data(api,root)
        calls.append(api.count[2])
        test=frames(api)
        if original is None:
            original=corpus
            extra=test
        same(corpus,original,"all native decisions")
        same(extra,test,"boundary bytes")
    same(calls,[43184]*3,"register calls")
    return funcs,original,extra


def stats(runs):
    separate=[]
    for index in (1,2):
        ratios=[x[0]/x[index] for x in runs]
        separate.append(dict(median=median(ratios),wins=sum(r>1 for r in ratios),
                             min=min(ratios),max=max(ratios)))
    return dict(medians=[median(column) for column in zip(*runs,strict=True)],
                contrasts=separate,ns=runs,met=separate[1]["median"]>=1.10 and separate[1]["wins"]>=20)


def evaluate(lib,api,funcs,corpus):
    paths,x,s=corpus
    n=len(x)
    keys=[[reg,api.gate,api.temporal,api.joint] for reg in funcs]
    args=[(ct.c_void_p*4)(*[ct.cast(f,ct.c_void_p).value for f in row]) for row in keys]
    jobs=(ct.c_int64*len(paths))(*paths)
    x=(ct.c_int32*n)(*x)
    baseline=(ct.c_int32*len(s))(*s)
    expected=[bytes(baseline),bytes((ct.c_int32*n)(*s[::4]))]
    out=[(ct.c_int32*len(s))(),(ct.c_int32*n)()]
    execute,repeat=lib.evaluate_paths,lib.replay_register
    execute.argtypes=[ct.c_void_p,ct.c_uint64,ct.c_void_p,ct.c_size_t,ct.c_void_p,ct.c_size_t,ct.c_void_p]
    repeat.argtypes=[ct.c_void_p,ct.c_void_p,ct.c_size_t,ct.c_void_p,ct.c_void_p,ct.c_size_t,ct.c_void_p]
    execute.restype=repeat.restype=ct.c_uint64
    def call(index,kind):
        params=(args[index],1,jobs,36,x,n,out[0]) if kind==0 else (args[index],jobs,36,x,baseline,n,out[1])
        fn=execute if kind==0 else repeat
        ct.memset(out[kind],0x74,len(expected[kind]))
        start=perf_counter_ns()
        value=fn(*params)
        duration=perf_counter_ns()-start
        same(value,n,"all rows")
        same(bytes(out[kind]),expected[kind],"bytewise state")
        return duration
    same(len(paths),144,"paths")
    same(n,13509,"input")
    for f in range(3):
        for k in (0,1):
            call(f,k)
    runs=[[],[]]
    schedule=list(permutations(range(3)))*4
    for j,order in enumerate(schedule):
        for kind in ([0,1] if j%2==0 else [1,0]):
            trial=[0]*3
            for index in order:
                trial[index]=call(index,kind)
            runs[kind].append(trial)
    return dict(full=stats(runs[0]),register=stats(runs[1]),
                state=sha256(expected[0]).hexdigest(),plan=schedule,order=ORDER)


def main(root,reg,temporal,gate,joined,build,out):
    api=Joined(reg,temporal,gate,joined)
    try:
        funcs,corpus,extra=qualify(api,root,build)
        with TemporaryDirectory() as temp:
            caller=Path(temp)/"record.so"
            subprocess.run(["cc",*FLAGS,HERE/"register_caller.c","-o",caller],check=True)
            report=evaluate(ct.CDLL(str(caller)),api,funcs,corpus)
            report.update(library=digest(caller),variants=PIN,boundaries=extra,
                          software={k:digest(HERE/k) for k in ("register_profile.py","event_host.c",
                                                               "event_host.py","register_caller.c")})
        same(report["state"],read("event_host_result.json")["observations"],"prior results")
        with out.open("x") as f:
            json.dump(report,f,sort_keys=True,indent=2)
            f.write("\n")
        for key in ("full","register"):
            print(key,report[key]["medians"],report[key]["contrasts"],report[key]["met"])
    finally:
        api.close()


if __name__=="__main__":
    main(*(Path(p).resolve() for p in sys.argv[1:]))
