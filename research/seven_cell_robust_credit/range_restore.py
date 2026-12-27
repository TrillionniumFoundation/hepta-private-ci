"""Cold workers maintain sufficient statistics for the fixed two-window certificate."""
from hashlib import sha256
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

from splitrisk_offer import G,N,ZERO,check,inputs,packed
from lowerflow_offer import FRESH,SHIFT,box,certify,choose,observe
from lowerflow_cpu import PIN as FLOW_PIN
from quarter_bare import mapped

PIN = "71063abaaea4ee99cc88cd5609e538379af519f5491560de00f70093bd951df8"
MAGIC = b"RANGEM01"
HEADER = struct.Struct(">8sII32s32s32s32s")
BOUND = 2048
BAD = 2**64-1
EMPTY = bytes(32)


def digest(blob):
    return sha256(blob).digest()


def scope(n,seed):
    return digest(b"lowerflow.history.v1"+bytes.fromhex(PIN)+bytes.fromhex(FLOW_PIN)
                  +struct.pack(">II",n,seed))


def raw_panel(n,seed,g):
    values = observe(inputs(n,seed,g,0),inputs(n,seed,g,1))
    return np.stack(values,axis=2)


def encode(state,n,g,identity,previous,source,decision):
    check(state.shape==(n,5,2,2) and state.dtype==np.int64)
    check(state.min()>=-1024 and state.max()<=1023)
    return HEADER.pack(MAGIC,n,g,identity,previous,source,decision)+state.astype("<i2").tobytes()


def recover(raw,n,g,identity,witness):
    check(len(raw)==HEADER.size+40*n and digest(raw)==witness)
    magic,lines,age,owner,previous,source,decision = HEADER.unpack_from(raw)
    check((magic,lines,age,owner)==(MAGIC,n,g,identity))
    check((age==0)==(previous==EMPTY) and source!=EMPTY and decision!=EMPTY)
    state = np.frombuffer(raw,dtype="<i2",offset=HEADER.size).astype(np.int64).reshape(n,5,2,2)
    check(np.all(state[...,0]<=state[...,1]))
    check(np.all(state[:,1,:,0]<=state[:,4,:,0]) and np.all(state[:,4,:,1]<=state[:,1,:,1]))
    for i,(lo,hi) in enumerate(((-56,56),(-167,167),(308,716),(-172,172),(-167,167))):
        check(state[:,i].min()>=lo and state[:,i].max()<=hi)
    return state


def native_pairs(fn,*columns):
    arrays = np.broadcast_arrays(*columns)
    values = (fn(*map(int,row)) for row in zip(*(a.flat for a in arrays),strict=True))
    raw = np.fromiter(values,dtype=np.uint64,count=arrays[0].size).reshape(arrays[0].shape)
    check(np.all(raw<BOUND**2))
    value = raw.astype(np.int64)
    low,high = value//BOUND-1024,value%BOUND-1024
    check(np.all(low<=high))
    return np.stack((low,high),axis=-1)


def merge(fn,left,right):
    result = native_pairs(fn,left[...,0]+1024,left[...,1]+1024,right[...,0]+1024,right[...,1]+1024)
    check(np.array_equal(result[...,0],np.minimum(left[...,0],right[...,0])))
    check(np.array_equal(result[...,1],np.maximum(left[...,1],right[...,1])))
    return result


def fold(fn,raw):
    pair = np.repeat(raw[:,0,...,None],2,axis=-1)
    for j in range(1,raw.shape[1]):
        pair = merge(fn,pair,np.repeat(raw[:,j,...,None],2,axis=-1))
    return pair


def interpret(state,latest,fn):
    n = len(state)
    def ordinary(k,e,center,span):
        pair = state[:,k]
        low = np.maximum(pair[...,1]-e,center-span)
        high = np.minimum(pair[...,0]+e,center+span)
        check(np.all(low<=high))
        return (low-e)[:,None,:],(high+e)[:,None,:]
    group = np.arange(n)[:,None]%4
    noise = np.where(group<2,56,10)+np.where(group%2==0,56,10)+3
    def slope(window):
        a = state[:,1]
        return native_pairs(fn,a[...,0]+1024,a[...,1]+1024,
                            window[...,0]+1024,window[...,1]+1024,noise)
    first,last = slope(state[:,4]),slope(latest[:,1])
    pl = np.minimum(first[...,0],last[...,0])[:,None,:]
    ph = np.maximum(first[...,1],last[...,1])[:,None,:]
    return ordinary(0,16,0,40),(pl,ph),ordinary(2,60,512,144),ordinary(3,36,0,136)


def native_guard(fn):
    def apply(a,b,p,reference):
        x,y,q = np.broadcast_arrays(a+SHIFT,b+SHIFT,p)
        args = zip(x.flat,y.flat,q.flat,strict=True)
        stream = (fn(int(first),int(second),int(probability)) for first,second,probability in args)
        got = np.fromiter(stream,dtype=np.int64,count=q.size).reshape(q.shape)-SHIFT
        check(np.array_equal(got,reference))
        return got
    return apply


def stamp(bounds):
    return digest(b"".join(packed(v) for pair in bounds for v in pair)).hex()


def write(path,content):
    with path.open("xb") as f:
        check(f.write(content)==len(content))
        f.flush()
        os.fsync(f.fileno())
    check(path.read_bytes()==content)


def mapping(memory,flow,owned):
    return mapped(memory,PIN,"rangemem",owned),mapped(flow,FLOW_PIN,"lowerflow",owned)["lower_mix"]


def worker(memory,flow,work,n,seed,g,witness):
    check(0<=g<G and n in (64,N) and len(witness)==32)
    identity = scope(n,seed)
    if g:
        old = recover((work/f"{g-1}.bin").read_bytes(),n,g-1,identity,witness)
    else:
        check(witness==EMPTY)
        old = None
    owned = []
    try:
        ops,mix = mapping(memory,flow,owned)
        raw = raw_panel(n,seed,g)
        check(raw.shape==(n,24,4,2))
        source = digest(packed(raw))
        latest = fold(ops["merge_pair"],raw)
        state = np.empty((n,5,2,2),dtype=np.int64)
        if old is None:
            state[:,:4] = latest
            state[:,4] = latest[:,1]
        else:
            state[:,:4] = merge(ops["merge_pair"],old[:,:4],latest)
            state[:,4] = old[:,4]
        bounds = interpret(state,latest,ops["target_range"])
        margin = certify(bounds,native_guard(mix))
        actions = choose(margin)
        decision = digest(packed(actions))
        result = encode(state,n,g,identity,witness,source,decision)
        check(np.array_equal(recover(result,n,g,identity,digest(result)),state))
        write(work/f"{g}.bin",result)
        return dict(generation=g+1,source=source.hex(),prior=witness.hex(),state=digest(result).hex(),
                    box=stamp(bounds),limits=digest(packed(margin)).hex(),choice=decision.hex(),
                    changes=int((actions!=ZERO).sum()),size=len(result))
    finally:
        for fd in owned:
            os.close(fd)


def refusal(blob,n,g,identity,pin):
    try:
        recover(blob,n,g,identity,pin)
    except ValueError:
        return 1
    raise AssertionError("accepted invalid state")


def negatives(blob,n,g,identity,previous):
    key = digest(blob)
    results = [
        refusal(blob,n,g+1,identity,key),
        refusal(blob,n,g,EMPTY,key),
        refusal(blob,n,g,identity,EMPTY),
        refusal(blob[:-1],n,g,identity,key),
        refusal(blob+b"a",n,g,identity,key),
        refusal(blob,n+1,g,identity,key),
    ]
    # With a recomputed summary digest, reject structural inconsistencies too.
    def bad(fields):
        copy = bytearray(blob)
        for k,v in fields:
            struct.pack_into("<h",copy,HEADER.size+2*k,v)
        return refusal(copy,n,g,identity,digest(copy))
    results.extend([bad([(0,2),(1,1)]),bad([(0,-57)]),bad([(8,-1)]),
                    bad([(4,0),(5,0),(16,1),(17,1)])])
    if previous is not None:
        results.append(refusal(previous,n,g-1,identity,key))
    return sum(results)


def boundaries(fn,estimate):
    from itertools import product
    count = invalid = 0
    test = (0,1,512,1023,1024,2046,2047,2048,BAD)
    for a,b,c,d in product(test,repeat=4):
        good = a<=b<2048 and c<=d<2048
        target = min(a,c)*2048+max(b,d) if good else BAD
        check(fn(a,b,c,d)==target)
        count += 1
        invalid += int(not good)
    values = (0,856,857,956,972,1024,1076,1092,1191,1192,BAD)
    for a,b,c,d in product(values,repeat=4):
        for e in (0,23,69,115,116,BAD):
            lo = max(-52,d-1024-e,b-1024-e-16)
            hi = min(52,c-1024+e,a-1024+e+16)
            good = (857<=a<=c<=d<=b<=1191 and e<=115 and lo<=hi)
            target = (lo-e+1024)*2048+(hi+e+1024) if good else BAD
            check(estimate(a,b,c,d,e)==target)
            count += 1
            invalid += int(not good)
    return dict(checked=count,rejected=invalid)


def replay(memory,flow,n,seed):
    owned = []
    try:
        ops,_ = mapping(memory,flow,owned)
        edge = boundaries(ops["merge_pair"],ops["target_range"])
    finally:
        for fd in owned:
            os.close(fd)
    counts = 0
    prior = EMPTY
    prev = None
    results = []
    with TemporaryDirectory() as directory:
        work = Path(directory)
        for g in range(G):
            run = subprocess.check_output([sys.executable,"-B",__file__,"worker",str(memory),str(flow),
                                           directory,str(n),str(seed),str(g),prior.hex()])
            report = json.loads(run)
            blob = (work/f"{g}.bin").read_bytes()
            check(report["prior"]==prior.hex() and report["state"]==digest(blob).hex())
            counts += negatives(blob,n,g,scope(n,seed),prev)
            prior = digest(blob)
            prev = blob
            results.append(report)
        # Reference reconstruction starts only after all HIA worker exits.
        history = []
        for g,report in enumerate(results):
            visible = [inputs(n,seed,g,s) for s in (0,1)]
            history.append(observe(*visible))
            source = digest(packed(np.stack(history[-1],axis=2))).hex()
            check(source==report["source"])
            reference = box(history,0)
            expected = certify(reference)
            picks = choose(expected)
            check(report["box"]==stamp(reference))
            check(report["limits"]==digest(packed(expected)).hex())
            check(report["choice"]==digest(packed(picks)).hex())
            check(report["changes"]==int((picks!=ZERO).sum()))
            if seed==FRESH and n==N:
                base = json.loads(Path(__file__).with_name("lowerflow_cpu.json").read_bytes())["result"]
                record = base["rows"][g]["arms"]["history"]
                check(report["changes"]==record["changed"])
                check(int(expected.max(1).sum())==record["bound"])
    return dict(n=n,seed=seed,summary_bytes=40*n,header=HEADER.size,initial_observation_bytes=24*8*2*n,
                fold_calls=(24*G-1)*n*8,slope_calls=G*n*4,continuation_calls=G*n*500,
                negative_load_cases=counts,boundary=edge,results=results)


if __name__=="__main__":
    os.umask(0o077)
    if sys.argv[1]=="worker":
        reply = worker(*map(Path,sys.argv[2:5]),*map(int,sys.argv[5:8]),bytes.fromhex(sys.argv[8]))
    else:
        check(sys.argv[1] in ("smoke","full"))
        width,seed = (64,11907) if sys.argv[1]=="smoke" else (N,FRESH)
        reply = replay(Path(sys.argv[2]),Path(sys.argv[3]),width,seed)
    print(json.dumps(reply,sort_keys=True))
