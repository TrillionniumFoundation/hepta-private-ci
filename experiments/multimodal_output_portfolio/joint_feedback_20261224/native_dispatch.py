"""Exercise the HIA uint32 dispatcher on all active intervals and integer boundary cases."""
import base64
import json
from ctypes import CDLL,c_uint32
from hashlib import sha256
from pathlib import Path
import zlib
import numpy as np
from dispatch import dispatch,workload,Q,RETRY,REJECT
from verify_spoken import require,read
from verify_ewt import sha


def evidence():
    info=read("dispatch-build.json")
    raw=(json.dumps(workload(),separators=(",",":"))+"\n").encode()
    require(info["source"]==sha("dispatch.hia") and info["workload"]==sha256(raw).hexdigest()
            and info["cost"]==sha256(Path("cost.json").read_bytes().replace(b"1260",b"1536")).hexdigest()
            and info["objective"]==sha("objective.json") and info["core_admitted"] and not info["adopted"])
    require(info["backend"]=="hia-direct" and not info["llvm"] and not info["external_assembler"] and
            [x["claim"]for x in info["checks"]if x["status"]=="proved"]==
            ["core_admission","encoding_check","lowering_refinement"])
    return info


def bind(path):
    z=evidence()
    require(sha(path)==z["shared"] and path.stat().st_size==z["bytes"])
    fn=CDLL(str(path.resolve())).dispatch
    fn.restype=c_uint32
    fn.argtypes=[c_uint32]*4
    require(sha(path)==z["shared"])
    return fn


def decode(meta):
    codes=meta["codes"]
    result={}
    for k,v in meta["orders"].items():
        a=np.frombuffer(zlib.decompress(base64.b64decode(v,validate=True)),"<u4").reshape(12,3,len(codes),16)
        require((a.sum(-1)==Q).all() and (a[:,:,:,8:]==0).all())
        result[k]=a[:,:,:,:8].copy()
    return result


def compress(row):
    a=np.cumsum(row)
    require(len(row)==8 and a[-1]==Q and min(row)>=0)
    return tuple((int(i),int(a[i]))for i in np.flatnonzero(row))


def choose(fn,state,order,draw):
    count=0
    for k,end in order:
        out=fn(state,k,end,draw)
        count+=1
        if out!=RETRY:
            require(out==k)
            return k,count
    raise ValueError("uncovered draw")


def check(fn,orders):
    count=refused=ties=0
    def example(*args):
        nonlocal count,refused
        n=fn(*args)
        require(n==dispatch(*args))
        count+=1
        refused+=int(n==REJECT)
    for item in workload()["cases"]:
        example(*item["arguments"])
    for state in range(2049):
        for k in range(10):
            for draw in (0,Q-1,Q):
                example(state,k,Q,draw)
    unique=np.unique(np.concatenate([z.reshape(-1,8)for z in orders.values()]),axis=0)
    for row in unique:
        plan=compress(row)
        for k,v in plan:
            for r in (v-1,v):
                if r<Q:
                    t,c=choose(fn,1792,plan,r)
                    require(t==int(np.searchsorted(row.cumsum(),r,side="right")))
                    ties+=c
    return dict(single=count,rejected=refused,orders=len(unique),endpoints=ties)
