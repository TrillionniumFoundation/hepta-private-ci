"""C-backed local frame reuse. Each request and each reply still crosses the Python ABI."""
import ctypes as C
from hashlib import sha256
from itertools import permutations
import json
from pathlib import Path
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from limit_execute import gather,sweep,HERE
from limit_native import build,Local,frame
from native_head import check


def compile_session(work):
    check(sys.byteorder=="little" and C.sizeof(C.c_void_p)==8,"ABI")
    source = HERE/"limit_buffer.c"
    out = work/"session.so"
    check(not out.exists(),"fresh")
    compiler = ["cc","-std=c11","-O3","-Wall","-Wextra","-Werror","-pedantic","-fPIC","-shared",
                "-Wl,-z,defs,-z,noexecstack,-z,relro,-z,now,--build-id=none"]
    subprocess.run(compiler+[str(source),"-o",str(out)],check=True,timeout=12)
    lib = C.CDLL(str(out.resolve()))
    p,t,u = C.c_void_p,C.c_size_t,C.c_uint32
    for name,result,args in (("buffer_size",t,[]),("initialize",C.c_int,[p,p,p,p,t,u]),
                             ("route",C.c_int,[p,u,u]),("feedback",C.c_int,[p,u,u,u,u]),
                             ("state",C.c_int,[p,p,t])):
        method = getattr(lib,name)
        method.restype = result
        method.argtypes = args
    return lib,dict(compiler=compiler,source=sha256(source.read_bytes()).hexdigest(),
                    bytes=lib.buffer_size())


class Buffered:
    def __init__(self,lib,pair,prior,K):
        self.lib,self.kernels = lib,pair
        check(K in (300,500) and len(prior)==50,"shape")
        cells = []
        for d,z in prior:
            check(len(z)==10,"peers")
            cells.append(d)
            cells.extend(34*d+value for value in z)
        self.storage = C.create_string_buffer(lib.buffer_size())
        check(lib.initialize(self.storage,pair[0].invoke,pair[1].invoke,
                             frame(cells),len(cells),K)==0,"initialize")
        self.k = K//20
        self.n = 0

    def request(self,i,b):
        check(type(i) is int and 0<=i<10 and type(b) is int and 0<=b<5,"observation")
        code = self.lib.route(self.storage,i,b)
        check(code>=0,"rejected proposal")
        self.n += 1
        offer,j = divmod(code,256)
        self.last_offer = -1 if offer==10 else offer
        return -1 if j==10 else j

    def reply(self,n,j,y,c):
        check(type(n) is int and 1<=n<=500 and type(j) is int and 0<=j<10
              and type(y) is int and y in (0,1) and type(c) is int and 1<=c<=32,"feedback")
        check(self.lib.feedback(self.storage,n,j,y,c)==0,"rejected reply")

    def state(self):
        out = (C.c_uint32*(24+self.k))()
        check(self.lib.state(self.storage,out,len(out))==0,"state")
        return list(out)


def reference(a):
    return [a.n,10 if a.pending==-1 else a.pending,a.denials,a.balance]+a.load+a.gain+a.loss


def compare(lib,pair,traces):
    rounds = 0
    completed = 0
    for K,prior,steps in traces:
        a = Local(pair,prior,K)
        b = Buffered(lib,pair,prior,K)
        check(reference(a)==b.state(),"initial")
        for i,group,j,y,c in steps:
            check(a.request(i,group)==b.request(i,group)==j and a.last_offer==b.last_offer,"offer")
            check(reference(a)==b.state(),"reservation")
            if j>=0:
                a.reply(a.n,j,y,c)
                b.reply(b.n,j,y,c)
                check(reference(a)==b.state(),"update")
                completed += 1
            rounds += 1
    return dict(streams=len(traces),requests=rounds,feedback=completed,
                fields_compared_at=len(traces)+rounds+completed)


def timing(lib,pair,traces):
    def run():
        t0 = perf_counter_ns()
        counts = 0
        for K,prior,steps in traces:
            b = Buffered(lib,pair,prior,K)
            for i,group,j,y,c in steps:
                check(b.request(i,group)==j,"timing action")
                if j>=0:
                    b.reply(b.n,j,y,c)
                    counts += 1
        elapsed = perf_counter_ns()-t0
        check(counts==7304,"step count")
        return elapsed
    times = {"python":[],"framed":[],"buffered":[]}
    for order in list(permutations(times))*2:
        for name in order:
            value = run() if name=="buffered" else sweep(pair,traces,name=="framed")
            times[name].append(value)
    mid = {k:median(v) for k,v in times.items()}
    return dict(wall_ns=times,median_ns=mid,
                ratios_to_buffered={k:t/mid["buffered"] for k,t in mid.items()},
                faster=mid["buffered"]<min(mid["python"],mid["framed"]))


def prepare(hia,cc,matrix,d):
    pair,images = build(Path(hia),Path(cc),d)
    receipt = json.loads((HERE/"limit_execute.json").read_bytes())
    check(images==receipt["compiler"],"identical programs")
    lib,meta = compile_session(d)
    report,traces = gather(pair,matrix)
    check(receipt["comparisons"]==report,"inputs")
    out = dict(bridge=meta,programs={k:v["artifact"] for k,v in images.items()},
               checks=compare(lib,pair,traces))
    return out,lib,pair,traces


if __name__=="__main__":
    with TemporaryDirectory() as work:
        out,lib,pair,traces = prepare(*sys.argv[1:4],Path(work))
        print(json.dumps(out,sort_keys=True,indent=2))
        if len(sys.argv)==5:
            with Path(sys.argv[4]).open("x") as dest:
                print(json.dumps(timing(lib,pair,traces),sort_keys=True,indent=2),file=dest)
