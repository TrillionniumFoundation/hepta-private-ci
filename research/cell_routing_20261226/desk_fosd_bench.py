"""Isolate one prebound call. Preserve an optimized C control using the same buffers."""
import ctypes as ct
from hashlib import sha256
import json
from pathlib import Path
import statistics
import sys
from time import perf_counter_ns as clock

from desk_fosd import Native,OUT,check,encode,reference
from desk_fosd_small import corpus


class Control(Native):
    def __init__(self,folder):
        lib = folder/"desk_fosd_c.so"
        check(lib.is_file() and not lib.is_symlink() and sha256(lib.read_bytes()).hexdigest()==
              "d2701ff1210b7c50d309fc499cbee2447a7c21ce19e852ed8c08e63601de5879","C build")
        self.library = ct.CDLL(str(lib.resolve()))
        self.fn = self.library.f0
        self.fn.argtypes = [ct.c_void_p,ct.c_uint64]*3
        self.fn.restype = ct.c_uint64
        self.reference = reference


def bench(folder):
    hia,c = Native(folder),Control(folder)
    checked = 0
    for d,n in corpus():
        check(hia.checked(d,n,23)==c.checked(d,n,23),"equivalent implementation")
        checked+=1
    samples = {}
    reps = 1500
    for m in (1,4,16,64):
        weights = {divmod((j*23+11)%64,8):72 for j in range(m)}
        data = encode(weights,m)
        aa,ra = hia.bind(data,40,0)
        ab,rb = c.bind(data,40,0)
        fa,fb = hia.fn,c.fn
        expect = reference(data,40,0)
        def measure(key,n):
            t = clock()
            if key=="hia":
                for _ in range(n):
                    a = fa(*aa)
            elif key=="c":
                for _ in range(n):
                    b = fb(*ab)
            else:
                for _ in range(n):
                    v = reference(data,40,0)
            cost = clock()-t
            value = (a,ra(40,0)) if key=="hia" else (b,rb(40,0)) if key=="c" else v
            check(value==expect,"result")
            return cost
        keys = ["hia","c","python"]
        values = {key:[] for key in keys}
        for key in keys:
            measure(key,50)
        for j in range(9):
            for name in keys[j%3:]+keys[:j%3]:
                values[name].append(measure(name,reps))
        samples[m] = dict(batches_ns=values,median_ns={k:statistics.median(v)/reps for k,v in values.items()})
    return dict(checked=checked,reps=reps,samples=samples)


if __name__=="__main__":
    print(json.dumps(bench(Path(sys.argv[1])),sort_keys=True,separators=(",",":")))
