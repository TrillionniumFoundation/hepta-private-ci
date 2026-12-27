"""Native HIA/C test harness for reciprocal edges on the pinned desk graph."""
import ctypes
from hashlib import sha256
import json
import os
from pathlib import Path
from random import Random
from statistics import median
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns as now
import numpy as np
from action_transfer.price import Panel
from .desk_direction import Directed,wire,parse
from .desk_discover import build as prepare, play, ORDERS
from .wide_peer import need

HERE = Path(__file__).resolve().parent
FMT = struct.Struct("<BB4Q")


def build(dest):
    import hia_residual_probe as compiler
    tick = now()
    _,binary,pin = compiler.pinned_source(*(Path(os.environ[k]).resolve()
                                           for k in ("CHAIN","TOOL","CCHIA")))
    raw = (HERE/"desk_link_native.hepta").read_bytes()
    hia,meta = compiler.build_kernel(raw,binary,dest)
    th = now()-tick
    tick = now()
    src = HERE/"desk_link_native.c"
    cc = dest/"desk_link_native.so"
    opts = ["-std=c11","-O3","-Wall","-Wextra","-Werror","-fPIC","-shared","-Wl,--build-id=none"]
    subprocess.run(["gcc",*opts,str(src),"-o",str(cc)],check=True,timeout=30)
    tc = now()-tick
    provenance = dict(binding=pin,driver=sha256(Path(compiler.__file__).read_bytes()).hexdigest(),
                      source=sha256(raw).hexdigest(),hia=meta,c=sha256(cc.read_bytes()).hexdigest(),
                      c_source=sha256(src.read_bytes()).hexdigest(),flags=opts,numpy=np.__version__,
                      gcc=subprocess.check_output(["gcc","--version"]).decode().splitlines()[0])
    functions = {}
    tick = now()
    for name,p in (("hia",hia),("c",cc)):
        fn = ctypes.CDLL(str(p)).f0
        fn.argtypes = [ctypes.c_void_p,ctypes.c_uint64]*3
        fn.restype = ctypes.c_uint64
        functions[name] = fn
    return functions,provenance,dict(hia_build=th,c_build=tc,load=now()-tick)


def validate(frame,room=16):
    if len(frame)!=34 or room<16:
        return 102,None
    x,y,*m = FMT.unpack(frame)
    if x>=60 or y>=60 or x==y:
        return 100,None
    a,b,c,d = [set(i for i in range(64) if v>>i&1) for v in m]
    if (any(i>=60 for i in a|b|c|d) or x in a|b or y in c|d or
            y in a or x in d or (y in b)!=(x in c)):
        return 101,None
    return 0,((1,sum(1<<k for k in a&b&c&d)) if y in b else (0,0))


def check_native(fs):
    rng = Random(6460)
    cases = [(b"",16),(bytes(35),16),(bytes(34),15)]
    for x,y in ((0,59),(59,1),(1,0),(30,30),(0,60),(255,61)):
        for k in range(96):
            z = rng.getrandbits
            a,b,c,d = [z(60)&~((1<<x)|(1<<y)) for _ in range(4)]
            if k&1 and max(x,y)<60:
                c |= 1<<x
                b |= 1<<y
            m = [a,b,c,d]
            if k>=32:
                m[k%4] |= 1<<(60+k%4 if k<64 else min((x,y)[k%2],63))
            cases.append((FMT.pack(x,y,*m),16+k%7))
    for mask in range(32):
        a,b,c,d = [(mask>>j&1)<<59 for j in range(4)]
        cases.append((FMT.pack(2,5,a,b|((mask>>4)<<5),c|((mask>>4)<<2),d),16))
    status = {}
    for frame,room in cases:
        result = validate(frame,room)
        k = str(result[0])
        status[k] = status.get(k,0)+1
        buf = Panel(frame,room)
        for fn in fs.values():
            buf.timed(fn,result)
    need(set(status)=={"0","100","101","102"},"status")
    return status


def native_class(fs,records):
    class Native(Directed):
        def __init__(self,scores,method):
            super().__init__(scores,method)
            self.outgoing = [0]*60
            self.incoming = [0]*60
            self.reached = [set() for _ in range(60)]
            self.sources = [set() for _ in range(60)]

        def learn(self,pair,forward):
            if pair in self.edges:
                return False
            x,y = pair
            need(0<=min(x,y) and max(x,y)<60 and x!=y,"edge")
            start = now()
            row = FMT.pack(x,y,self.outgoing[x],self.incoming[x],self.outgoing[y],self.incoming[y])
            packed = now()-start
            buf = Panel(row)
            prior = (y,x) in self.edges
            nb = self.reached[x]&self.sources[x]&self.reached[y]&self.sources[y] if prior else set()
            expected = (0,(int(prior),sum(1<<k for k in nb)))
            buf.timed(fs["hia"],expected)
            reverse,bits = struct.unpack("<QQ",ctypes.string_at(buf.args[2],16))
            buf.timed(fs["c"],expected)
            records.append((row,packed,reverse,bits))
            self.reached[x].add(y)
            self.sources[y].add(x)
            self.outgoing[x] |= 1<<y
            self.incoming[y] |= 1<<x
            self.edges.add(pair)
            if forward:
                self.pending.add(pair)
            if reverse and bits:
                links = self.sym.graph
                links[x].add(y)
                links[y].add(x)
                while bits:
                    z = (bits&-bits).bit_length()-1
                    links[x].add(z)
                    links[y].add(z)
                    links[z].update((x,y))
                    bits &= bits-1
                self.sym.saved.clear()
            return True
    return Native


def time_batch(fs,rows):
    data = [Panel(row) for row,_,_,_ in rows]
    raw = {k:[] for k in fs}
    for turn in range(-2,10):
        for key in (("hia","c") if turn%2==0 else ("c","hia")):
            fn = fs[key]
            for buf in data:
                ctypes.memset(buf.args[2],0xa5,16)
            start = now()
            failed = 0
            for buf in data:
                failed |= fn(*buf.args)
            elapsed = now()-start
            need(failed==0,"native")
            for buf,(_,_,a,b) in zip(data,rows,strict=True):
                buf.check((0,(a,b)))
            if turn>=0:
                raw[key].append(elapsed)
    return dict(raw=raw,median={k:median(v) for k,v in raw.items()},packing=sum(v[1] for v in rows))


def run(args):
    heads,g,stream = prepare(args)
    prev = json.loads((HERE/"desk_direction.json").read_bytes())
    with TemporaryDirectory() as d:
        fs,meta,cost = build(Path(d))
        checks = check_native(fs)
        reports = {}
        times = {}
        for o in ORDERS:
            for n in range(4):
                key = f"7.distinct.{o}.{n}.ring.both"
                records = []
                factory = native_class(fs,records)
                start = now()
                r = play(heads["7.distinct"],g,stream,o,"both","ring",n,factory,None,wire,parse)
                full = now()-start
                need(r==prev[key],"actual execution")
                reports[key] = dict(trace=r["trace"],count=len(records),reverse=sum(a for _,_,a,_ in records),
                    triangles=sum(b.bit_count() for _,_,_,b in records),
                    frames=sha256(b"".join(v[0] for v in records)).hexdigest())
                times[key] = dict(replay=full,**time_batch(fs,records))
    return dict(meta=meta,build_ns=cost,checks=checks,reports=reports,timing_ns=times)


if __name__=="__main__":
    print(json.dumps(run(sys.argv[1:]),indent=2,sort_keys=True))
