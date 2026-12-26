"""Prefix replay. No production traffic. Cost in ns. Exact moments on Q12 features."""
import json
from pathlib import Path
import sys
import numpy as np
from threadpoolctl import threadpool_limits
from .source import need,get,inputs,K
from .fit import bp,pack,SEEDS,WIDTH,errors,hidden,stats,ridge,digest,infer,SCALE
from .score import HERE,group,summarize,masks,bounds
from .quadratic import clock,interval


def measured(f):
    start=clock()
    p=f()
    return p,interval(start)


def fresh(p,block,seed,i,*,epochs=8):
    need(epochs in (1,8))
    x,t=block
    y=np.eye(K)[t]
    rng=np.random.default_rng([seed,i])
    params=tuple(z.copy() for z in p)
    m,v=([np.zeros_like(z) for z in params] for _ in range(2))
    step=0
    for _ in range(epochs):
        perm=rng.permutation(len(x))
        for idx in range(0,len(perm),512):
            j=perm[idx:idx+512]
            _,db,dw=errors(x[j],y[j],*params)
            step+=1
            for z,u,q,r in zip(params,m,v,(db,dw),strict=True):
                u*=.9
                u+=.1*r
                q*=.999
                q+=.001*r*r
                z-=.003*(u/(1-.9**step))/(np.sqrt(q/(1-.999**step))+1e-8)
    return params


class State:
    """Per-source rows for the readout. This tracks no dependency of the backbone itself."""
    def __init__(self,b):
        self.b=b.copy()
        self.g=np.zeros((WIDTH+1,WIDTH+1))
        self.c=np.zeros((WIDTH+1,K))
        self.parts={}

    def add(self,i,xy):
        need(i not in self.parts)
        x,y=xy
        need(len(x)==len(y) and np.isfinite(x).all() and np.isin(y,np.arange(K)).all())
        need(len(x)>0 and int(self.g[-1,-1])+len(x)<=2**26)
        g,c=stats(hidden(x,self.b),y)
        need(np.isfinite(g).all() and np.isfinite(c).all())
        self.parts[i]=(g,c)
        self.g+=g
        self.c+=c

    def drop(self,keys):
        need(len(set(keys))==len(keys)>0 and set(keys)<self.parts.keys())
        for i in keys:
            g,c=self.parts.pop(i)
            self.g-=g
            self.c-=c

    def model(self):
        need(len(self.parts)>0)
        return self.b,ridge(self.g,self.c)

    def check(self,other):
        for key in ("b","g","c"):
            need(getattr(self,key).tobytes()==getattr(other,key).tobytes())
        need(self.parts.keys()==other.parts.keys())
        need(digest(self.model())==digest(other.model()))


def init(b,blocks,ids):
    s=State(b)
    for i in ids:
        s.add(i,blocks[i])
    return s,s.model()


def insert(s,i,xy):
    s.add(i,xy)
    return s.model()


def remove(s,ids):
    s.drop(ids)
    return s.model()


def history(parts,known):
    pairs=[]
    for v in parts:
        x,y=inputs(v,0)
        pairs.append((x.astype(float),y,v["offset"]))
    keep=masks(known,[k for v in parts for k in v["keys"]])
    return pairs,keep


def rows(p,panel):
    pairs,keep=panel
    all_rows=np.vstack([group(y,infer(p,x),o) for x,y,o in pairs])
    return all_rows,all_rows[keep]


def compare(p,panel):
    score={k:rows(v,panel) for k,v in p.items()}
    return {k:dict(raw=summarize(a),unique=summarize(b),digest=digest(p[k])) for k,(a,b) in score.items()}


def removal(s,base,blocks,test,cost,seed):
    ids=[8,11,15]
    pruned,cost["drop"]=measured(lambda:remove(s,ids))
    keep=[i for i in range(16) if i not in ids]
    (rebuilt,full),cost["rebuild"]=measured(lambda:init(base[0],blocks,keep))
    s.check(rebuilt)
    out=compare(dict(pruned=pruned,rebuilt=full),test)
    if seed==41:
        remaining=keep[1:]
        wrong,cost["stale"]=measured(lambda:remove(s,[0]))
        def clean():
            new=bp(blocks[1:8],seed)
            return init(new[0],blocks,remaining)
        (target,p),cost["relearn"]=measured(clean)
        need(set(remaining)==s.parts.keys()==target.parts.keys())
        need(not np.array_equal(s.b,target.b))
        out.update(compare(dict(stale=wrong,clean=p),test))
        out["changed"]=sum(int(np.count_nonzero(infer(p,x)!=infer(wrong,x))) for x,_,_ in test[0])
        out["changed_unique"]=int(np.count_nonzero(np.concatenate([
            np.add.reduceat((infer(p,x)!=infer(wrong,x)).astype(np.int64),o[:-1]) for x,y,o in test[0]])[test[1]]))
    return out


def evaluate(out):
    for split,doc in [("train","train"),("test","holdout")]:
        need(json.loads((out/split/"manifest.json").read_bytes())==
             json.loads((HERE/(doc+".json")).read_bytes()))
    pins=json.loads((HERE/"fixed.json").read_bytes())
    blocks=pack(out,0)
    known=set(k for i in range(8) for k in get(out,i)["keys"])
    panels={}
    for i in range(8,16):
        part=get(out,i)
        panels[i]=history([part],known)
        known.update(part["keys"])
    test=history([get(out,i) for i in range(16,20)],known)
    need(test[1].sum()==4700)
    results={}
    times={}
    for seed in SEEDS:
        cost={}
        times[seed]=cost
        base,cost["init"]=measured(lambda:bp(blocks[:8],seed))
        need(digest(base)==digest(bp(blocks[:8],seed)))
        (s,head),cost["scan"]=measured(lambda:init(base[0],blocks,range(8)))
        p=dict(still=base,head=head,new=base,full=base)
        data=dict(prefix={},arrival={},pooled={})
        results[seed]=data
        unique={k:[] for k in p}
        for i in range(8,17):
            if i in (8,12,16):
                data["prefix"][i]=compare(p,test)
            if i==16:
                break
            data["arrival"][i]=compare(p,panels[i])
            for k,v in p.items():
                unique[k].append(rows(v,panels[i])[1])
            jobs={"head":lambda:insert(s,i,blocks[i]),
                  "new":lambda:fresh(p["new"],blocks[i],seed,i),
                  "full":lambda:bp(blocks[:i+1],seed)}
            order=list(jobs)
            for k in order[i%3:]+order[:i%3]:
                p[k],cost[f"{i}_{k}"]=measured(jobs[k])
        need(digest(p["full"])==pins[f"all_16_{seed}_bp"])
        a={k:np.vstack(v) for k,v in unique.items()}
        data["pooled"]={k:summarize(x) for k,x in a.items()}
        data["gaps"]={k:bounds(a["head"],a["still"],a[k]) for k in ("new","full")}
        (r,h),cost["check"]=measured(lambda:init(base[0],blocks,range(16)))
        r.check(s)
        data["withdrawal"]=removal(s,base,blocks,test,cost,seed)
    return results,times


if __name__=="__main__":
    with threadpool_limits(limits=1):
        r,t=evaluate(Path(sys.argv[1]))
    Path(sys.argv[2]).write_text(json.dumps(t,sort_keys=True,indent=2)+"\n")
    print(json.dumps(r,sort_keys=True,indent=2))
