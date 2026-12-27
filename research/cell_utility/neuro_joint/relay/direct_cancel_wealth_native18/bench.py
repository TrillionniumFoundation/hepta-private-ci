"""Check causal input recovery, then time repeated native calls inside a C loop."""
from collections import defaultdict
import ctypes as C
from hashlib import sha256
from pathlib import Path
from time import process_time_ns,perf_counter_ns as now
import subprocess
import struct
from .native import Trial
from ..direct_cancel_wealth18.weights import Q,W,predict,rational,reserve
from ..direct_cancel_cells.model import LABELS
from ..direct_repeated.study import check


HERE = Path(__file__).resolve().parent
PASSES = 4
ROUNDS = 6
ARMS = ("hia","c","copy")


class Frame(C.Structure):
    _fields_ = [("input",C.c_void_p),("size",C.c_uint64),("expected",C.c_uint64*7)]


def compile_loop(dest):
    obj = dest/"loop.so"
    flags = ["-std=c11","-O3","-Wall","-Wextra","-Werror","-fPIC","-shared","-Wl,--build-id=none"]
    t = now()
    subprocess.run(["gcc",*flags,str(HERE/"loop.c"),"-o",str(obj)],check=True,timeout=30)
    build = now()-t
    t = now()
    library = C.CDLL(str(obj))
    library.run.argtypes = [C.c_void_p,C.POINTER(Frame),C.c_uint64,C.c_uint64]
    library.run.restype = C.c_uint64
    library.copy_only.argtypes = [C.c_void_p,C.c_uint64]*3
    library.copy_only.restype = C.c_uint64
    return library,dict(binary=sha256(obj.read_bytes()).hexdigest(),flags=flags),dict(loop_build=build,loop_load=now()-t)


def pair(w,options,label,d):
    p = predict(w,options)
    v = reserve(w,options,label,d)
    check(v==rational(w,options,label,d),"rational update")
    header = struct.pack("<16I",*w,*(u for row in options for u in row))
    return (header+struct.pack("<II",3,d),p+w),(header+struct.pack("<II",label,d),p+v)


def validate(fns,frames):
    for frame,values in frames:
        check(len(frame)==72,"payload")
        for kernel in fns.values():
            Trial(frame).invoke(kernel,(0,values))


def inspect_frames(fns,streams):
    rows = []
    total = 0
    for key,groups in streams.items():
        for group in groups:
            states = {2:(W//4,)*4,4:(W//4,)*4}
            for _,y,endpoints,options,forecasts in group:
                total += 1
                for d,w in states.items():
                    label = LABELS.index(y)
                    first,paid = pair(w,options,label,d)
                    reference = forecasts[0,1,2,3]["step4" if d==2 else "step8"]
                    check(first[1][:3]==paid[1][:3]==reference,"reference forecast")
                    validate(fns,(first,paid))
                    states[d] = paid[1][3:]
                    rows.extend((first,paid))
    check(total==2026 and len(rows)==8104,"coverage")
    return rows


class Panel:
    def __init__(self,rows):
        self.n = len(rows)
        self.frames = (Frame*self.n)()
        self.store = []
        h = sha256()
        for i,(data,answer) in enumerate(rows):
            buf = C.create_string_buffer(data)
            self.store.append(buf)
            frame = self.frames[i]
            frame.input = C.addressof(buf)
            frame.size = len(data)
            frame.expected[:] = answer
            h.update(data+bytes(frame.expected))
        self.commitment = h.hexdigest()

    def measure(self,lib,fns,arm,passes):
        fn = lib.copy_only if arm=="copy" else fns[arm]
        args = fn,self.frames,self.n,passes
        cpu = process_time_ns()
        wall = now()
        code = lib.run(*args)
        elapsed = now()-wall
        used = process_time_ns()-cpu
        check(code==0,"native output")
        return elapsed,used


def trial(lib,fns,rows,timing):
    audit,costs = {},{}
    for label,data in (("forecast",rows[::2]),("paid",rows[1::2]),("pair",rows)):
        t = now()
        test = Panel(data)
        prep = now()-t
        for arm in ARMS:
            test.measure(lib,fns,arm,1)
        audit[label] = dict(calls=len(data),events=len(rows)//2,commitment=test.commitment)
        if not timing:
            continue
        results = defaultdict(list)
        for i in range(ROUNDS):
            k = i%len(ARMS)
            order = ARMS[k:]+ARMS[:k]
            if i>=len(ARMS):
                order = order[::-1]
            for arm in order:
                results[arm].append(test.measure(lib,fns,arm,PASSES))
        costs[label] = dict(prepare=prep,times=results)
    return audit,costs
