"""Compile a batched HIA dispatcher, then verify every path against the frozen routing control."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

import numpy as np

import bridge as br
from bridge_trial import average,dump
from native_head import compile_head
from probe_build import studies
from scout import LOCK
from teachers import HERE, require, prefix

MAGIC = b"BRG1"
BOUND = 8*prefix.Q
LIMIT = 32768
HEADER = 197
SCALE = (1 << np.arange(24)).astype(np.int64)


def source(dim):
    require(dim==24,"layout")
    return (HERE/"bridge_route.hepta").read_bytes()


def domain(k):
    require(k in br.SCENES,"schema")
    return br.OLD_KEYS.index(k) if k in br.OLD_KEYS else 2


def header(schema,heads):
    require(type(schema) is int and 0<=schema<3 and heads.dtype==np.int64 and heads.shape==(2,24)
            and ((-BOUND<=heads)&(heads<=BOUND)).all(),"parameters")
    return MAGIC+bytes([schema])+(heads+BOUND).astype("<u4").tobytes()


def encode(schema,heads,ids,x):
    require(x.ndim==2 and x.shape==(len(ids),24) and x.dtype==np.int64 and 0<len(ids)<=LIMIT
            and ((x==0)|(x==1)).all() and (x[:,-1]==1).all(),"rows")
    require(ids.shape==(len(x),) and ids.dtype==np.uint8 and (ids<3).all(),"interfaces")
    body = ((x@SCALE)*256+ids).astype("<u4").tobytes()
    return header(schema,heads)+body


def host(schema,heads,ids,x):
    # Read just the selected head on each row.
    hit = ids==schema
    out = np.empty(len(x),np.uint8)
    for k,mask in enumerate((~hit,hit)):
        out[mask] = 2*k+((x[mask]@heads[k])>0)
    return out.tobytes()


def native(op,packet,n):
    status,raw = op.call(packet,n)
    require(status==0 and len(raw)==n,"HIA routing")
    return raw


def bad(op,frame,n,code):
    status,raw = op.call(frame,n)
    require(status==code and raw==bytes([165])*n,"reject before output")


def qualify(op):
    heads = np.zeros((2,24),np.int64)
    heads[:,0] = [-BOUND,BOUND]
    heads[:,-1] = [BOUND,-BOUND]
    x = np.zeros((3,24),np.int64)
    x[:,23]=1
    x[-1,0]=1
    ids = np.arange(3,dtype=np.uint8)
    batch = encode(1,heads,ids,x)
    for n in (0,1,2,4):
        bad(op,batch,n,100)
    for v in (batch[:100],batch[:-1],batch+b"x"):
        bad(op,v,3,100)
    bad(op,batch[:HEADER],0,100)
    bad(op,batch[:HEADER]+batch[HEADER:HEADER+4]*(LIMIT+1),LIMIT+1,100)
    bad(op,b"x"+batch[1:],3,101)
    for offset in range(5,HEADER,4):
        for v in (2*BOUND+1,2**32-1):
            bad(op,batch[:offset]+v.to_bytes(4,"little")+batch[offset+4:],3,102)
    for i in range(3):
        for j in (0,127):
            index = HEADER+4*i+3
            bad(op,batch[:index]+bytes([j])+batch[index+1:],3,103)
    # All pairs of advertised and observed single-byte interfaces.
    allowed = 0
    for a in range(256):
        start = MAGIC+bytes([a])+batch[5:HEADER]
        for b in range(256):
            frame = start+bytes([b,0,0,128])
            if a>=3 or b>=3:
                bad(op,frame,1,101 if a>=3 else 103)
            else:
                require(native(op,frame,1)==bytes([2 if a==b else 1]),"schema pair")
                allowed += 1
    tie = encode(0,heads,np.array([0,1],np.uint8),x[[2,2]])
    require(native(op,tie,2)==bytes([2,0]),"zero scores")
    return dict(allowed=allowed,rejected=65536-allowed,weight_errors=96,bias_errors=6,
                size_errors=9,tag_errors=1,ties=2)


def enumerate_features(op):
    # A fixed complementary pair, exact integer host sums for every 23-bit variable feature vector.
    v = np.array([((i*7919)%23-11)*8641993 for i in range(23)]+[0],np.int64)
    heads = np.vstack((v,-v))
    start = header(1,heads)
    block = np.arange(LIMIT,dtype=np.int64)
    positive = ties = 0
    stamp = sha256()
    for n in range(0,1<<23,LIMIT):
        bits = block+n+(1<<23)
        # Subset sums deliberately computed with a different recurrence than the native lane loop.
        if n==0:
            subset = np.zeros(1,np.int64)
            for value in v[:15]:
                subset = np.concatenate((subset,subset+value))
        fixed = sum(v[j] for j in range(15,23) if (n>>j)&1)
        score = subset+fixed
        ties += int((score==0).sum())
        positive += int((score>0).sum())
        for k in (0,1):
            expected = (2*k+((score if k==0 else -score)>0)).astype(np.uint8).tobytes()
            packet = start+((bits<<8)+k).astype("<u4").tobytes()
            result = native(op,packet,LIMIT)
            require(result==expected,"packed mask")
            stamp.update(result)
    return dict(mask_count=1<<23,heads=2,positive_first=positive,ties_per_head=ties,digest=stamp.hexdigest())


def replay(op,tau,tele):
    base = (HERE/"bridge_lock.json").read_bytes()
    require(sha256(base).hexdigest()==LOCK,"parent lock")
    lock = json.loads(base)
    for k,v in lock["files"].items():
        require(sha256((HERE/k).read_bytes()).hexdigest()==v,"training source")
    material = studies(tau,tele)
    train,test = (br.panels(material,i) for i in (0,2))
    cases,frames,manifest = {},[],{}
    for tag,receipt in lock["training"].items():
        scene,h,i = tag.rsplit("_",2)
        args = scene,int(h),int(i)
        old,_,new = br.roles(*args)
        models,record = br.fit(*br.prep(train,*args))
        require(dump(receipt)==dump(record),"model fingerprint")
        schema = domain(scene)
        heads = np.stack([models[0]["frozen"],models[128]["soft"]])
        parts = (*old,new)
        x = np.vstack([test[k].x for k in parts])
        ids = np.concatenate([np.full(len(test[k].x),domain(k[0]),np.uint8) for k in parts])
        packet = encode(schema,heads,ids,x)
        actual = native(op,packet,len(ids))
        require(actual==host(schema,heads,ids,x),"host difference")
        values = np.frombuffer(actual,np.uint8)
        offset = 0
        metrics = []
        for j,k in enumerate(parts):
            p = test[k]
            n = len(p.x)
            route = int(j==4)
            w = heads[route]
            got = values[offset:offset+n]
            require((got//2==route).all() and ((got%2)==(p.x@w>0)).all(),"row consistency")
            metrics.append(p.measure(w))
            offset += n
        require(offset==len(ids),"incomplete")
        previous = average(metrics[:4])
        entry = dict(**metrics[-1],**{"old_"+k:v for k,v in previous.items()})
        cases.setdefault(scene+"_"+h,[]).append(entry)
        manifest[tag] = dict(rows=len(ids),new=len(test[new].x),bytes=len(packet),
                             input=sha256(packet).hexdigest(),output=sha256(actual).hexdigest())
        frames.append((packet,len(ids),actual,(schema,heads,ids,x)))
    mean = average([average(v) for v in cases.values()])
    reference = json.loads((HERE/"scout_score.json").read_bytes())
    require(dump(mean)==dump(reference["means"]["route_0"]),"published routing score")
    summary = {k:sum(v[k] for v in manifest.values()) for k in ("rows","new","bytes")}
    return dict(manifest=manifest,means=mean,summary=summary),frames


def measure(op,frames):
    table = {}
    for k in range(4):
        arms = ("numpy","ready","packed")
        for method in (arms if k%2==0 else arms[::-1]):
            start = perf_counter_ns()
            for packet,n,gold,args in frames:
                if method=="numpy":
                    result = host(*args)
                elif method=="ready":
                    result = native(op,packet,n)
                else:
                    result = native(op,encode(*args),n)
                require(result==gold,"timing result")
            table.setdefault(method,[]).append(perf_counter_ns()-start)
    return table


def run(hia,compiler,tau,tele,report,timing):
    with TemporaryDirectory() as root:
        op,meta = compile_head(hia,compiler,Path(root),24,generator=source)
        checks = qualify(op)
        exhaustive = enumerate_features(op)
        detail,frames = replay(op,tau,tele)
        clocks = measure(op,frames)
    files = {k:sha256((HERE/k).read_bytes()).hexdigest() for k in (
        "bridge_native.py","bridge_route.hepta","native_head.py","scout_score.json","scout_lock.json")}
    with report.open("xb") as f:
        f.write(dump(dict(compiler=meta,tests=checks,exhaustive=exhaustive,files=files,parent=LOCK,**detail)))
    with timing.open("xb") as f:
        f.write(dump(clocks))


if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
