"""Compile the existing sparse HIA head and independently check the public first-turn panel."""
from hashlib import sha256
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import process_time_ns,perf_counter_ns

import numpy as np

from native_head import compile_head
from talk_circuit_run import inputs
from talk_compact import assess
from talk_data import need
from talk_fit import wire
from talk_native import BITS,LANES,certify,cover,score,select,separation
from talk_words import joint,system


def check_levels(z,w,active,truth):
    table = cover(active)
    reference = z@w
    l1 = abs(z).sum(axis=1).A1.astype(np.int64)
    target = [reference.argmax(axis=1),(reference@table).argmax(axis=1)]
    first = separation(np.eye(len(active),dtype=np.int64))
    second = separation(table)
    data = {}
    for bits in BITS:
        q = np.rint(w*(1<<bits)).astype(np.int64)
        s = z.astype(np.int64)@q
        gain = s@table
        # The comparison to a floating reference is empirical. The integer
        # bounds refer to exact dot products of the stored binary weights.
        checks = [certify(s,first,l1,target[0]),certify(gain,second,l1,target[1])]
        need(all(c["conflicts"]==0 for c in checks))
        data[str(bits)] = dict(checks=checks,**assess(select(s,active,table),truth))
    return data


def replay(backend,args):
    x,y,_,z,truth = args
    g,b,active = system(x,y)
    need(len(active)==157 and z.shape==(4700,2056))
    w = joint(g,b,64)
    q = np.rint(w*(1<<24)).astype(np.int64)
    table = cover(active)
    exemplar = z.astype(np.int64)@q
    labels = check_levels(z,w,active,truth)
    oracle = assess(select(z@w,active,table),truth)
    def one(key):
        start = perf_counter_ns(),process_time_ns()
        transport = [0,0]
        if key=="native":
            output,transport = score(backend,z,q)
        elif key=="integer":
            output = z.astype(np.int64)@q
        else:
            need(key=="float")
            output = z@w
        choices = select(output,active,table)
        cost = [perf_counter_ns()-start[0],process_time_ns()-start[1]]
        report = assess(choices,truth)
        if key!="float":
            need(np.array_equal(output,exemplar))
            need(all(report[k]==labels["24"][k] for k in report))
        else:
            need(report==oracle)
        return dict(transport=transport,**report),cost
    keys = ("native","integer","float")
    summary = {k:one(k)[0] for k in keys}
    elapsed = {k:[] for k in keys}
    for i in range(3):
        for k in keys[i:]+keys[:i]:
            r,t = one(k)
            need(r==summary[k])
            elapsed[k].append(t)
    return (dict(summary=summary,levels=labels,rows=len(truth),cols=len(active),terms=z.nnz,
                 max_l1=int(abs(z).sum(axis=1).max()),checked=exemplar.size,
                 digest=sha256(exemplar.astype("<i8").tobytes()).hexdigest(),
                 maximum=int(abs(q).max())),elapsed)


def run(toolchain,compiler,args,tmp=None):
    with TemporaryDirectory(dir=tmp) as dest:
        kernel,info = compile_head(toolchain,compiler,Path(dest),LANES)
        result,elapsed = replay(kernel,args)
    return dict(native=info,**result),elapsed


if __name__=="__main__":
    root,compiler,cache,words,clock = map(Path,sys.argv[1:])
    r,t = run(root,compiler,inputs(cache,words))
    clock.write_text(wire(t))
    print(wire(r),end="")
