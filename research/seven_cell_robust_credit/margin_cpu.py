"""Native lookup tables, integer dot products and per-site reductions for every bounded rule."""
from hashlib import sha256
from itertools import product
import json
import os
from pathlib import Path
import sys
from time import perf_counter_ns

import numpy as np

from fremont_reference import recorded
from hour_numeric import BAD,Kernel
from margin_pairs import sample
from quarter_bare import mapped
from scale_audit import check
from settle_split_check import digest


PIN = "f8f9bc5d0c5c46a837755442615443f3df637d362c87d61f99e9551ec377be0d"
PARAMETERS = (-4,-2,-1,0,1,2,4)
OPTIONS = list(product(PARAMETERS,repeat=6))


def tables(lib):
    descriptors = []
    try:
        fn = mapped(lib,PIN,"margin",descriptors)
        tested = 0
        rows = []
        for a in range(-127,128):
            row = []
            for b in range(-4,5):
                t = fn["term"](a+127,b+4)
                check(t==508+a*b)
                row.append(t-508)
                tested += 1
            rows.append(row)
        for s in range(6097):
            for gap in {0,1,3047,3048,8000000,max(0,s-3048),max(0,s-3049),max(0,s-3047)}:
                check(fn["prefer"](s,gap)==int(s>3048+gap))
                tested += 1
        for k,a,b in (("term",254,8),("prefer",6096,8000000)):
            for x,y in ((a+1,b),(a,b+1),(BAD,0),(0,BAD),(BAD,BAD)):
                check(fn[k](x,y)==BAD)
                tested += 1
        return np.array(rows,dtype=np.int16),tested
    finally:
        while descriptors:
            os.close(descriptors.pop())


def inputs(root,base,image):
    info = recorded("margin_pack.json")
    api = Kernel(base)
    try:
        # Keep both library descriptors distinct until all lookups finish.
        # A closed /proc/self/fd name can be reused by the dynamic loader.
        lookup,tests = tables(image)
        raw,labels = sample(root,api)
        check(info["rows"]==labels and info["input"]==digest(raw))
    finally:
        api.close()
    x = np.frombuffer(raw,dtype=[("x","i1",6),("d","<u2"),("a","<i4"),("h","i1")])
    start = np.cumsum([0]+[r[2] for r in labels[:-1]])
    check((np.abs(x["a"].astype(np.int64)).sum()<2**31) and np.all(np.diff(start)>0))
    return info,x,start,lookup,tests


def scan(root,base,image,out):
    begin = perf_counter_ns()
    info,x,start,lookup,tests = inputs(root,base,image)
    features = x["x"].astype(np.int16)
    gap = x["d"].astype(np.int16)
    loss = x["a"].astype(np.int32)
    hit = x["h"].astype(np.int32)
    report = np.empty((len(OPTIONS),len(start),3),dtype="<i4")
    checks = 0
    masks = sha256()
    moves = 0
    read = perf_counter_ns()
    for j in range(0,len(OPTIONS),256):
        values = np.array(OPTIONS[j:j+256],dtype=np.int16)
        v = values@features.T
        direct = sum(lookup[features[:,i]+127,values[:1,i]+4] for i in range(6))
        check(np.array_equal(direct,v[0]))
        checks += len(direct)
        switch = v>gap
        moves += int(switch.sum())
        masks.update(switch.astype(np.uint8).tobytes())
        for k,w in enumerate((loss,hit,1)):
            report[j:j+len(values),:,k] = np.add.reduceat(switch*w,start,axis=1,dtype=np.int32)
    check(np.all(report[OPTIONS.index((0,)*6)]==0))
    raw = report.tobytes()
    with out.open("xb") as fh:
        fh.write(raw)
    print(json.dumps(dict(prep_ns=read-begin,compute_ns=perf_counter_ns()-read)),file=sys.stderr)
    return dict(configs=len(OPTIONS),positions=len(x),input=info["input"],summary=digest(raw),
                mask=masks.hexdigest(),moves=moves,native=tests,recomputed=checks)


if __name__=="__main__":
    print(json.dumps(scan(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
