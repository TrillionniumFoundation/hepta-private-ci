"""Replay bounded local HIA additions, source removal and batched 32-way choices."""
from collections import Counter,defaultdict
from hashlib import sha256
import json
from pathlib import Path
import random
import statistics
import struct
import sys
from tempfile import TemporaryDirectory
from time import process_time_ns

import numpy as np
from native_head import compile_head
from order_repeat import NAMES,ask,check,fit,generate,remove,score,source
import order_telecom as t

HERE = Path(__file__).resolve().parent
LIMIT = 2**32-1
SIZE = 4224
BLANK = bytes(SIZE)
U32 = np.dtype("<u4")


def words(packet):
    return np.frombuffer(packet,dtype=U32,count=1056).reshape(33,32)


def encode(bank):
    counts = [0]*1056
    for s in bank:
        prev = 32
        for y in s:
            check(0<=y<32)
            counts[32*prev+y] += 1
            prev = y
    return struct.pack("<1056I",*counts)


def query(table,states):
    return bytes([2])+table+b"".join(struct.pack("<BI",last,mask) for last,mask in states)


def reference(frame,cap):
    bad = lambda code:(code,bytes([165])*cap)
    if not frame:
        return bad(1)
    if frame[0] in (0,1):
        if len(frame)!=2*SIZE+1 or cap!=SIZE:
            return bad(1)
        left = words(frame[1:]).astype(np.int64)
        right = words(frame[1+SIZE:])
        out = left+right if frame[0]==0 else left-right
        if out.min()<0 or out.max()>LIMIT:
            return bad(2)
        return 0,out.astype(U32).tobytes()
    if frame[0]!=2 or not 1<=cap<=512 or len(frame)!=1+SIZE+5*cap:
        return bad(1)
    matrix = words(frame[1:])
    ids = bytearray()
    for prev,mask in struct.iter_unpack("<BI",frame[1+SIZE:]):
        if prev>32 or not mask:
            return bad(2)
        row = matrix[prev]
        ids.append(max((j for j in range(32) if mask>>j&1),key=row.__getitem__))
    return 0,bytes(ids)


def checks(kernel):
    most = struct.pack("<1056I",*([LIMIT]*1056))
    unit = bytes(SIZE-4)+struct.pack("<I",1)
    op = bytes([2])+BLANK
    q = query(BLANK,[(32,1)])
    cases = [(b"",0,1),(bytes([3])+BLANK*2,SIZE,1),(b"\0"+BLANK,0,1),
             (b"\0"+BLANK*2,SIZE-1,1),(b"\1"+BLANK+unit,SIZE,2),
             (b"\0"+most+unit,SIZE,2),(b"\1"+most+most,SIZE,0),
             (b"\0"+most+BLANK,SIZE,0),(op,0,1),(q[:-1],1,1),(q,2,1),
             (query(BLANK,[(31,1),(33,1)]),2,2),(query(BLANK,[(0,2),(32,0)]),2,2),
             (query(BLANK,[(32,1)]*513),513,1),(query(most,[(32,LIMIT),(0,1<<31)]),2,0)]
    rng = random.Random(12017)
    for _ in range(12):
        vals = struct.pack("<1056I",*(rng.getrandbits(32) for _ in range(1056)))
        rows = [(rng.randrange(33),rng.randint(1,LIMIT)) for _ in range(512)]
        cases.append((query(vals,rows),512,0))
    for frame,cap,status in cases:
        result = kernel.call(frame,cap)
        check(result==reference(frame,cap) and result[0]==status)
    return len(cases)


def cohorts(folder,tele):
    for domain in ("airline","retail"):
        train,tests,d = source(folder,domain)
        for h,target in enumerate(NAMES):
            yield domain+"/"+target,train,h,tests[h]
    folds,_ = t.groups(tele)
    for name,values in folds.items():
        yield name,*values


def execute(kernel,folder,tele,keep):
    result = {}
    totals = Counter()
    def apply(packet,n,kind):
        rc,y = kernel.call(packet,n)
        check(rc==0 and (rc,y)==reference(packet,n))
        totals[kind] += 1
        totals[kind+"_bytes"] += len(packet)+n
        if kind!="update":
            keep[kind].append((packet,n,y))
        return y

    for name,train,h,test in cohorts(folder,tele):
        banks = [x for i,x in enumerate(train) if i!=h]
        models = {}
        records = {}
        for i,bank in enumerate(banks):
            cur = BLANK
            for s in bank:
                cur = apply(b"\0"+cur+encode([s]),SIZE,"update")
            check(cur==encode(bank))
            models[1<<i] = cur
        for mask in range(1,8):
            if mask not in models:
                low = mask&-mask
                models[mask] = apply(b"\0"+models[low]+models[mask^low],SIZE,"merge")
            bank = [s for i,g in enumerate(banks) if mask>>i&1 for s in g]
            packed = models[mask]
            check(packed==encode(bank))
            for i in range(3):
                if mask>>i&1:
                    deleted = apply(b"\1"+packed+models[1<<i],SIZE,"remove")
                    check(deleted==models.get(mask^(1<<i),BLANK))
            paths = [[] for _ in test]
            active = [(i,ask(y),32) for i,y in enumerate(test)]
            while active:
                rows = [(p,sum(1<<j for j in set(q))) for _,q,p in active]
                ids = apply(query(packed,rows),len(rows),"predict")
                totals["choices"] += len(ids)
                pending = []
                for (i,q,p),v in zip(active,ids,strict=True):
                    paths[i].append(v)
                    rest = remove(q,v)
                    if rest:
                        pending.append((i,rest,v))
                active = pending
            predicted = list(map(tuple,paths))
            ref = fit(bank,("transition",))
            check(predicted==[generate(ask(s),ref,"transition") for s in test])
            out = score(test,predicted,set())["all"]
            records[str(mask)] = dict(scores=out,table=sha256(packed).hexdigest(),
                                      choices=sha256(t.wire(predicted).encode()).hexdigest())
        result[name] = records
    for file in ("order_repeat.json","order_telecom.json"):
        for name,fold in json.loads((HERE/file).read_bytes())["folds"].items():
            check(fold["model"]["transition"]["all"]==result[name]["7"]["scores"])
    return dict(folds=result,counts=dict(totals))


def timing(kernel,keep):
    def clock(fn,items):
        start = process_time_ns()
        for msg,n,expected in items:
            check(fn(msg,n)==(0,expected))
        return process_time_ns()-start
    records = {}
    for k,items in keep.items():
        sample = {"native":[],"reference":[]}
        for j in range(7):
            for label in list(sample)[::(-1)**j]:
                fn = kernel.call if label=="native" else reference
                sample[label].append(clock(fn,items))
        records[k] = dict(ns=sample,calls=len(items),
                          median={key:statistics.median(v) for key,v in sample.items()})
    return records


def report(root,compiler,folder,tele):
    with TemporaryDirectory() as out:
        kernel,receipt = compile_head(root,compiler,Path(out),120,
                       generator=lambda _:(HERE/"order_transition.hia").read_bytes())
        keep = defaultdict(list)
        n = checks(kernel)
        data = execute(kernel,folder,tele,keep)
        data.update(build=receipt,boundary=n)
        return data,timing(kernel,keep)


if __name__=="__main__":
    data,clock = report(*map(Path,sys.argv[1:]))
    print(t.wire(data),end="")
    print(t.wire(clock),end="",file=sys.stderr)
