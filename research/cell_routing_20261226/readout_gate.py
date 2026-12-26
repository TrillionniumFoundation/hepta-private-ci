"""Evaluate two- and three-input HIA graphs learned from the same controlled 43 labels."""
import ctypes as ct
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np

from count_gate import arguments,kernel
from grow_routes import classify
from growth_eval import parts
from growth_fit import signature
from growth_world import CASES,Laboratory
from native_residual import PINS
from prefix import HERE,require
from time_state import digest
from validate_routes import budget,code,cube,report,sample

PIN = "2909bd0903d5562d40100189c40f66db63bdf0931553f83e5d1752885a6969cb"


def program(m):
    ids = m["ids"].tolist()
    k = len(ids)
    require(k in (2,3) and ids==sorted(set(ids)) and min(ids)>=0 and max(ids)<8,"ids")
    arrays = np.concatenate([m["origin"],m["maps"].ravel()])
    require(len(arrays)==4+(k-1)*16 and np.all((arrays>=0)&(arrays<4)),"maps")
    return bytes([k,*ids,*([8]*(3-k))])+arrays.astype(np.uint8).tobytes()+bytes((3-k)*16)


def native(fn,raw,expected):
    args,check = arguments(raw,len(expected)+7)
    require(fn(*args)==0,"valid graph")
    check(expected)
    return np.frombuffer(ct.string_at(args[2],len(expected)),dtype=np.uint8)


def controls(fn):
    def frame(k):
        return bytes([k,0,2,5 if k==3 else 8])+bytes(range(4))+bytes(32)
    base = frame(2)+bytes(2)
    bad = [(base[:-1],7),(base+b"x",1),(base,0),(frame(3)+bytes(2*65537),65537)]
    for j,v in ((0,1),(0,3),(1,2),(2,9),(3,5),(4,4),(23,5),(24,3),(39,1)):
        bad.append((base[:j]+bytes([v])+base[j+1:],1))
    for raw,cap in bad:
        args,verify = arguments(raw,cap)
        require(fn(*args)==1,"invalid graph")
        verify(b"")
    for k in (2,3):
        native(fn,frame(k)+bytes(2),bytes(1))
    return len(bad)


def main(root,chain,upstream,boot,checkout):
    n = budget()
    file = checkout/"hia_residual_probe.py"
    require(digest(file.read_bytes())==PINS[file.name],"probe")
    sys.path.insert(0,str(checkout))
    import hia_residual_probe as loader
    _,exe,_ = loader.pinned_source(chain,upstream,boot/"native-compiler")
    src = (HERE/"circuit_readout.hepta").read_bytes()
    raw = (HERE/"growth_lock.json").read_bytes()
    require(digest(raw)==PIN,"registry")
    meta = json.loads(raw)
    for k,h in meta["code"].items():
        require(digest((HERE/k).read_bytes())==h,"candidate generation")
    x = cube()
    encoded = code(x)
    require(np.array_equal(encoded,np.arange(len(x))),"ordering")
    rows = []
    info = {"code":{f:digest((HERE/f).read_bytes()) for f in
                    ("circuit_readout.hepta","readout_gate.py","validate_routes.py",
                     "VALIDATION_PLAN.md")}}
    with TemporaryDirectory() as t:
        library,info["build"] = loader.build_kernel(src,exe,Path(t))
        fn = kernel(library,"f0")
        info["invalid"] = controls(fn)
        for j in range(CASES):
            world = Laboratory(j,False)
            versions = []
            for k in (0,1):
                key = f"{j}_{k}"
                with np.load(root/(key+".npz"),allow_pickle=False) as file:
                    m = {a:file[a] for a in file.files}
                require(signature(m)==meta[key],"model")
                versions.append(parts(m,"probe"))
            for c,(m,other) in enumerate(zip(*versions,strict=True)):
                header = program(m)
                require(len(header)==40 and header==program(other),"intervention pairing")
                y = classify(m,"compiled",x)
                observed = native(fn,header+encoded.tobytes(),y.astype(np.uint8).tobytes())
                rows.append(sample(m,world,c,x,observed,n))
    info["comparisons"] = len(rows)*len(x)
    info["ledger"] = report(rows,n)
    print(json.dumps(info,sort_keys=True,separators=(",",":")))


if __name__=="__main__":
    main(*(Path(a).resolve() for a in sys.argv[1:]))
