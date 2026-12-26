"""Replay the 16 original Q12 feature shards through the stock HGM1 entry."""
from pathlib import Path
from hashlib import sha256
import json
import sys
import tempfile
from time import perf_counter_ns
import numpy as np
from threadpoolctl import threadpool_limits
from .fit import SCALE,WIDTH,pack,hidden,digest,bp,ridge,infer
from .source import K,get,need
from .stream import init,history,rows
from .score import HERE,summarize

LOCK={
    "hgm.hepta":"e9ffb86a538a36a79fa9d91c5c9ca855746534c9bc4bf6a5047c0d3f09156d51",
    "hgm.json":"19578c12cf6dd8b9e30041ee53ff613a7ec7d2c8d99ca5786ea048b35b195ded",
    "hgm.py":"087d32e1fbf8654bf93475502982c783cbd6dfe82aae1640723bd34c6fe5e638",
    "hia_full_residual_probe.py":"0fc2a4392dee254cc04303696f0c9ff34976a75884be677a89eb35e767351a12",
    "hia_residual_probe.py":"000d1d9a6a5fccbd6d52677bc4f57b0cc8fdaec4822b303e8e4a970409c5ce27",
}


def load(path):
    for name,key in LOCK.items():
        need(sha256((path/name).read_bytes()).hexdigest()==key)
    sys.path.insert(0,str(path.resolve()))
    import hgm
    need(Path(hgm.__file__).resolve().parent==path.resolve())
    return hgm


def frame(h,y):
    v=h*SCALE
    need(len(v)==len(y) and v.shape[1]==WIDTH+1 and 1<=len(v)<=16384)
    need(np.all(abs(v)<=SCALE) and np.all(v[:,-1]==SCALE) and np.all(np.rint(v)==v))
    need(np.isin(y,np.arange(K)).all())
    return b"HGM1"+len(y).to_bytes(4,"little")+np.column_stack((v+SCALE,y)).astype("<u2").tobytes()


def read(output,n):
    v=np.frombuffer(output,dtype="<i8")
    g=np.empty((49,49))
    c=np.empty((49,10))
    k=0
    for i in range(49):
        stop=k+49-i
        g[i,i:]=g[i:,i]=v[k:stop]
        c[i]=v[stop:stop+10]
        k=stop+10
    need(k==len(v) and g[-1,-1]==n*SCALE**2 and (c[-1]>=0).all())
    need(np.all(abs(g)<=n*SCALE**2) and np.all(abs(c)<=n*SCALE))
    need(np.array_equal(g[:,-1],c.sum(axis=1)*SCALE))
    return g/SCALE**2,c/SCALE


def replay(out,path,repo,hepta,compiler):
    hgm=load(path)
    for split,doc in [("train","train"),("test","holdout")]:
        need(json.loads((out/split/"manifest.json").read_bytes())==
             json.loads((HERE/(doc+".json")).read_bytes()))
    original=json.loads((HERE/"stream.json").read_bytes())["41"]
    blocks=pack(out,0)
    base=bp(blocks[:8],41)
    need(digest(base)==original["prefix"]["8"]["still"]["digest"])
    known=set(k for i in range(16) for k in get(out,i)["keys"])
    panel=history([get(out,i) for i in range(16,20)],known)
    times={}
    with tempfile.TemporaryDirectory() as dest:
        start=perf_counter_ns()
        lib,meta=hgm.build(repo,hepta,compiler,Path(dest))
        need(meta==json.loads((path/"hgm.json").read_bytes())["meta"])
        times["build"]=perf_counter_ns()-start
        vectors=[]
        batches=[]
        report={}
        for i,(x,y) in enumerate(blocks):
            start=perf_counter_ns()
            f=hidden(x,base[0])
            t1=perf_counter_ns()
            payload=frame(f,y)
            t2=perf_counter_ns()
            [(status,raw,call)],worker=hgm.worker(lib,meta,[(str(i),payload,hgm.SIZE)])
            need(status==0)
            g,c=read(raw,len(x))
            vectors.append((g,c))
            end=perf_counter_ns()
            start2=perf_counter_ns()
            candidate,_=init(base[0],blocks,[i])
            reference=perf_counter_ns()-start2
            need(np.array_equal(g,candidate.g) and np.array_equal(c,candidate.c))
            batches.append(dict(file=i,rows=len(y),wire=len(payload),words=hgm.WORDS))
            times[str(i)]=dict(hidden=t1-start,wire=t2-t1,worker=worker,call=call,
                combined=end-start,reference_with_solve=reference)
            if i<7:
                continue
            start=perf_counter_ns()
            gm,cm=[sum(z) for z in zip(*vectors,strict=True)]
            p=base[0],ridge(gm,cm)
            times[str(i)]["merge_fit"]=perf_counter_ns()-start
            _,clean=init(base[0],blocks,range(i+1))
            need(digest(clean)==digest(p))
            value=digest(p)
            record=original["arrival"][str(i+1)] if i<15 else original["prefix"]["16"]
            need(record["head"]["digest"]==value)
            a,b=rows(p,panel)
            changed=sum(int((infer(p,x)!=infer(clean,x)).sum()) for x,y,o in panel[0])
            need(changed==0)
            if i in (7,11,15):
                need(original["prefix"][str(i+1)]["head"]==dict(raw=summarize(a),
                     unique=summarize(b),digest=value))
            report[i+1]=dict(digest=value,changed=changed,unique=summarize(b))
        for i in (15,11,8):
            gm-=vectors[i][0]
            cm-=vectors[i][1]
        target=original["withdrawal"]["pruned"]
        p=base[0],ridge(gm,cm)
        a,b=rows(p,panel)
        need(dict(raw=summarize(a),unique=summarize(b),digest=digest(p))==target)
    return dict(prefix=report,withdrawn=digest(p),batches=batches,payment=False,production=False),times


if __name__=="__main__":
    with threadpool_limits(limits=1):
        report,t=replay(*map(Path,sys.argv[1:6]))
    Path(sys.argv[6]).write_text(json.dumps(t,sort_keys=True,indent=2)+"\n")
    print(json.dumps(report,sort_keys=True,indent=2))
