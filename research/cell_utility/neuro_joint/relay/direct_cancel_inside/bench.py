"""Check causal input recovery, then time repeated native calls inside a C loop."""
from collections import defaultdict
import ctypes as C
from hashlib import sha256
from pathlib import Path
from time import process_time_ns,perf_counter_ns as now
import subprocess
from ..direct_cancel_delta.verify import Bench,FRAME
from ..direct_repeated.study import check


HERE = Path(__file__).resolve().parent
PASSES = 64
ROUNDS = 10
ARMS = ("hia/edit","c/edit","hia/gradient","c/gradient","copy")


class Frame(C.Structure):
    _fields_ = [("input",C.c_void_p),("size",C.c_uint64),("expected",C.c_uint64*3)]


class Recording(Bench):
    def __init__(self,functions):
        super().__init__(functions)
        self.rows = defaultdict(list)

    def run(self,tag,initial,seq,answer):
        super().run(tag,initial,seq,answer)
        self.rows[tag].append((initial,bytes(seq),answer))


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


class Panel:
    def __init__(self,rows):
        self.n = len(rows)
        self.arrays = []
        self.store = []
        h = sha256()
        for variant in (0,1):
            frames = (Frame*self.n)()
            for i,(initial,seq,answer) in enumerate(rows):
                data = FRAME.pack(*initial,variant)+seq
                buf = C.create_string_buffer(data)
                self.store.append(buf)
                frame = frames[i]
                frame.input = C.addressof(buf)
                frame.size = len(data)
                frame.expected[:] = answer
                h.update(len(data).to_bytes(4,"little")+data+bytes(frame.expected))
            self.arrays.append(frames)
        self.commitment = h.hexdigest()

    def measure(self,lib,fns,arm,passes):
        index = int(arm.endswith("gradient"))
        fn = lib.copy_only if arm=="copy" else fns[arm.split("/")[0]]
        args = fn,self.arrays[index],self.n,passes
        cpu = process_time_ns()
        wall = now()
        code = lib.run(*args)
        elapsed = now()-wall
        used = process_time_ns()-cpu
        check(code==0,"native output")
        return elapsed,used


def trial(lib,recorder,timing):
    audit,costs = {},{}
    for label in ("single","batch"):
        rows = recorder.rows[label]
        t = now()
        test = Panel(rows)
        prep = now()-t
        for arm in ARMS:
            test.measure(lib,recorder.fns,arm,1)
        audit[label] = dict(calls=len(rows),events=sum(len(seq) for init,seq,ans in rows),
                            commitment=test.commitment)
        if not timing:
            continue
        results = defaultdict(list)
        for i in range(ROUNDS):
            k = i%len(ARMS)
            order = ARMS[k:]+ARMS[:k]
            if i>=len(ARMS):
                order = order[::-1]
            for arm in order:
                results[arm].append(test.measure(lib,recorder.fns,arm,PASSES))
        costs[label] = dict(prepare=prep,times=results)
    return audit,costs
