"""Input is uint8[batch,6]. Measure converted, prepacked and expanded alternatives."""
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter_ns
import json
import sys
import numpy as np

from planes_fixture import fixture
from planes_read import choose, parse, check
from planes_hia import dispatch, pack, unpack
from planes_validate import compile_model, cases


def measure(native,nodes,table,count):
    rows = cases()
    order = (np.arange(4096)*4051+2026)%4096
    blocks = rows[order].reshape(-1,count,6)
    tuples = [list(map(tuple,x.tolist())) for x in blocks]
    packed = [pack(x) for x in blocks]
    indexes = [z.copy() for z in order.reshape(-1,count)]
    expected = table[order].tobytes()
    power = np.array([1024,256,64,16,4,1],dtype=np.uint16)
    def direct():
        return b"".join(bytes(choose(nodes,s) for s in group) for group in tuples)
    def from_array():
        return b"".join(bytes(choose(nodes,s) for s in x.tolist()) for x in blocks)
    def expanded():
        return b"".join(table[x@power].tobytes() for x in blocks)
    def prepared():
        return b"".join(table[idx].tobytes() for idx in indexes)
    def full():
        return b"".join(unpack(dispatch(native,pack(x)),count).tobytes() for x in blocks)
    def invoke():
        return [dispatch(native,frame) for frame in packed]
    def verify(fn,v):
        if fn is invoke:
            v = b"".join(unpack(o,count).tobytes() for o in v)
        check(v==expected,fn.__name__)
    funcs = [direct,from_array,expanded,prepared,full,invoke]
    times = {fn.__name__:[] for fn in funcs}
    for fn in funcs:
        verify(fn,fn())
    for k in range(len(funcs)):
        for fn in funcs[k:]+funcs[:k]:
            start = perf_counter_ns()
            result = fn()
            duration = perf_counter_ns()-start
            verify(fn,result)
            times[fn.__name__].append(duration)
    return dict(rows=len(rows),calls=len(blocks),median_ns={k:median(v) for k,v in times.items()},
                ns=times)


def run(hia,compiler):
    with TemporaryDirectory() as tmp:
        directory = Path(tmp)
        fixture(directory)
        t0 = perf_counter_ns()
        nodes = parse(directory/"original.json",directory/"original.npz")
        t1 = perf_counter_ns()
        native,_ = compile_model(directory,"original",hia,compiler)
        t2 = perf_counter_ns()
        table = np.array([choose(nodes,s) for s in cases().tolist()],dtype=np.uint8)
        t3 = perf_counter_ns()
        return dict(read_ns=t1-t0,compile_including_read_ns=t2-t1,expand_ns=t3-t2,
                    timings={n:measure(native,nodes,table,n) for n in (1,4,8,16,32,64)})


if __name__ == "__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
