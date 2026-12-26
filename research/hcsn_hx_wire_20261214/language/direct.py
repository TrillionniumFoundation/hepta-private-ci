"""Sparse suffix readout of the boundary code. Only the sender sees tokens."""
import ctypes as ct
import json
import subprocess
import tempfile
import traceback
from pathlib import Path
from time import perf_counter as now
import flow

DEPTH=8
LIMIT=262000*4
thresholds=(1,2,3,5,8,12,16,24,32,48,64,100)
discounts=(.4,.6,.75,.85,.95)
def make_coder():
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/'c.so'
        subprocess.run(['g++','-std=c++17','-O3','-shared','-fPIC','-x','c++','-','-o',str(p)],
                       input=SOURCE,text=True,check=True)
        f=ct.CDLL(str(p)).communicate
        vec=lambda dtype:np.ctypeslib.ndpointer(dtype,flags=('C_CONTIGUOUS','ALIGNED'))
        f.argtypes=[vec(np.int64),vec(np.uint64),ct.c_int,ct.c_int,ct.c_int,
                    vec(np.float64),ct.c_double,ct.c_double,vec(np.float64)]
        f.restype=ct.c_int
        return f

def suffixes(x,width=T,depth=DEPTH):
    addr=np.zeros(len(x),np.uint64)
    for j in range(depth):
        addr[j:]|=x[:len(x)-j].astype(np.uint64)<<(7*j)
    mask=np.arange(len(x))%width+1
    bits=np.minimum(depth,mask).astype(np.uint64)*7
    return addr&((np.uint64(1)<<bits)-np.uint64(1))

def through(f,x,width=T,depth=DEPTH):
    tbl=np.ascontiguousarray(np.stack([flow._CALL.c.T,flow._PANIC.c.T],axis=2))
    code=np.empty(len(x),np.uint64)
    stats=np.array([0.,0.,0.,10.])
    assert f(np.ascontiguousarray(x,np.int64),code,len(x),width,depth,
             tbl,flow.C0,flow.P0,stats)==0
    return code,dict(max_control=stats[0],crossings=int(stats[1]),
                     max_error=stats[2],min_gap=stats[3])

def fit_level(code,targets,depth):
    mask=(1<<(7*depth))-1
    select=(np.arange(len(code))%T)+1>=depth
    key=(code[select]&mask)<<7|targets[select]
    keys,count=np.unique(key,return_counts=True)
    contexts,starts,types=np.unique(keys>>7,return_index=True,return_counts=True)
    totals=np.add.reduceat(count,starts)
    assert totals.sum()==len(key) and count.max()<2**32
    return keys,count,contexts,types,totals

def lookup(table,code,targets,depth):
    keys,count,contexts,types,totals=table
    ctx=code&((1<<(7*depth))-1)
    pair=ctx<<7|targets
    i=np.minimum(keys.searchsorted(pair),len(keys)-1)
    j=np.minimum(contexts.searchsorted(ctx),len(contexts)-1)
    ready=(np.arange(len(code))%T)+1>=depth
    seen=(contexts[j]==ctx)&ready
    return np.where(keys[i]==pair,count[i],0),np.where(seen,totals[j],0),types[j]

def advance(p,obs,limit,disc):
    count,total,types=obs
    return np.where(total>=limit,(np.maximum(count-disc,0.)+disc*types*p)/np.maximum(1,total),p)

def choose(train,valid,v):
    """Inputs are (context codes, one-step targets). No tuning on test."""
    prior=(np.bincount(train[1].astype(int),minlength=v)+.5)/(len(train[1])+v*.5)
    options=[(t,d) for t in thresholds for d in discounts]
    p=prior[valid[1]]
    scores={op:p.copy() for op in options}
    n={t:prior.nbytes for t in thresholds}
    candidates=[]
    tables=[]
    for k in range(1,DEPTH+1):
        tab=fit_level(*train,k)
        tables.append(tab)
        obs=lookup(tab,*valid,k)
        for t in thresholds:
            n[t]+=int(12*tab[3][tab[4]>=t].sum())
        for t,d in options:
            q=scores[t,d]=advance(scores[t,d],obs,t,d)
            candidates.append((float(-np.log2(q).mean()),k,t,d,n[t]))
    return prior,tables,[min(candidates),min(r for r in candidates if r[4]<=LIMIT)]

def score(prior,tables,opt,test):
    val,k,t,d,n=opt
    p=prior[test[1]]
    at=now()
    size=prior.nbytes
    for i,tab in enumerate(tables[:k],1):
        keep=np.repeat(tab[4]>=t,tab[3])
        keys=tab[0][keep]
        count=tab[1][keep].astype(np.uint32)
        size+=keys.nbytes+count.nbytes
        if len(keys)==0:
            continue
        ctx,start,types=np.unique(keys>>7,return_index=True,return_counts=True)
        table=keys,count,ctx,types,np.add.reduceat(count,start)
        obs=lookup(table,*test,i)
        p=advance(p,obs,1,d)
        assert np.isfinite(p).all() and p.min()>0 and p.max()<=1.0000001
    assert size==n
    z=-np.log2(p).reshape(-1,T).mean(1)
    return dict(k=k,t=t,d=d,bytes=size,val=val,bpc=float(z.mean()),
                chunks=[round(float(g.mean()),6) for g in np.array_split(z,15)],load_and_score_s=now()-at)

def main_direct():
    from platform import machine
    at=now()
    parts,v=corpus()
    f=make_coder()
    info=dict(machine=machine(),hash=HASH,download_compile=now()-at,parts=[])
    times=[]
    data=[]
    for i,x in enumerate(parts):
        n=len(x)-1 if i==0 else ((len(x)-1)//T)*T
        at=now()
        addr,stats=through(f,x[:n])
        elapsed=now()-at
        at=now()
        raw=suffixes(x[:n])
        stats.update(tokens=n,hx_s=elapsed,plain_s=now()-at)
        assert np.array_equal(addr,raw)
        stats['distinct']=len(np.unique(addr))
        info["parts"].append(stats)
        times.append(elapsed)
        data.append((addr,x[1:n+1].astype(np.uint64)))
    at=now()
    prior,tables,opts=choose(data[0],data[1],v)
    info["search_s"]=now()-at
    info["hx_fit_select_s"]=info["search_s"]+sum(times[:2])
    info["plain_fit_select_s"]=info["search_s"]+sum(p['plain_s'] for p in info['parts'][:2])
    info["selected"]=[score(prior,tables,row,data[2]) for row in opts]
    return info

if __name__=="__main__":
    try:
        out=json.dumps(main_direct(),separators=(",",":"),allow_nan=False)
    except Exception:
        out=json.dumps(dict(error=traceback.format_exc()[-1500:]))
    Path("result.json").write_text(out)
