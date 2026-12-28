"""Same dynamic model with/without pruning, and replay-only matched fanout controls."""
from collections import defaultdict
from pathlib import Path
import sys
import numpy as np

from massive_panel import LANG,body,require
from utf8_equal import prepare
from utf8_route_switch import base,rescue,profile,vote
from utf8_switch_live import MAIN,ALT,router


def dataset(path):
    agg=defaultdict(list)
    idx=defaultdict(list)
    offset=0
    for part in ("test","dev","b"):
        with np.load(path/(part+".npz"),allow_pickle=False) as f:
            for k in f.files:
                agg[k].append(f[k])
            for j,flag in enumerate(f["keep"]):
                labels=["b"] if part=="b" else [LANG[j%10],"old" if j%10<4 else "new"]
                for label in labels:
                    idx[part+"/"+label].append(offset+j)
                    if flag:
                        idx["clean/"+part+"/"+label].append(offset+j)
            offset+=len(f["n"])
    matrix=np.concatenate(agg["data"])
    n=np.concatenate(agg["n"])
    require(len(idx)==50 and len(n)==6940 and matrix.shape==(277154,21),"slices")
    row=np.arange(n.sum())
    start=n.cumsum()-n
    g={k:(np.array(i),n[i].sum()) for k,i in idx.items()}
    return dict(n=n,h=matrix[:,1:11],f=matrix[:,0],s=matrix[:,11:],g=g,full=np.concatenate(agg["full"]),
                ref=np.concatenate(agg["reference"]),x=np.concatenate(agg["x"]).astype(int),
                row=row,start=start,end=start+n-1,pos=row-np.repeat(start,n))


def match(data,edges,config,old):
    # Hold the ORIGINAL number of survivors fixed at each byte, not their identity.
    # This is a diagnostic oracle. It would require the original trace to deploy.
    n,h,f,start,row=(data[k] for k in ("n","h","f","start","row"))
    age=np.broadcast_to(n[:,None],(len(n),10)).copy()
    for k in range(4,33,config.every):
        keep=(old[3][start]>=start[:,None]+k).sum(axis=1)
        scores=np.where(age>=k,h[start+np.minimum(n,k)-1],np.inf)
        best=scores.argmin(axis=1)
        ranking=scores-24*edges[best] if k<config.until else scores
        ranks=np.argsort(np.argsort(ranking,kind="stable",axis=1),kind="stable",axis=1)
        age[(age>k)&(ranks>=keep[:,None])]=k
    count=age.sum(axis=1)
    require((count==old[2]).all(),"same active visits")
    stop=np.repeat(start[:,None]+age-1,n,axis=0)
    at=np.minimum(stop,row[:,None])
    loss=h[at,np.arange(10)]+(f[:,None]-f[at])
    m=loss.min(axis=1)
    prefix=m-np.log2(np.exp2(m[:,None]-loss).mean(axis=1))
    step=np.diff(prefix,prepend=0.)
    step[start]=prefix[start]
    return prefix,step,count,stop


def summarize(data,actual,target,visits):
    n=data["n"]
    delta=actual-target
    rates={k:[float(visits[i].sum()/d/10),float(delta[i].sum()/d)]
           for k,(i,d) in data["g"].items()}
    require((visits<=n*10).all() and np.isfinite(delta).all(),"valid")
    return dict(code=float(actual.sum()/n.sum()),weighted=float(delta.sum()/n.sum()),
        visits=int(visits.sum()),wins=int((delta< -1e-8).sum()),losses=int((delta>1e-8).sum()),
        worst=max(v[1] for v in rates.values()),failures=sum(v[0]>.5 or v[1]>.02 for v in rates.values()),
        maximum=float(delta.max()))


def analyze(data,edges,table,cfg,index):
    gate=vote(data,table,cfg.width,cfg.minimum)
    end,orig=data["end"],data["full"]
    dense=base(data,edges,(34,4,16,8,32))
    require(np.allclose(dense[0][end],orig,rtol=0.,atol=1e-8),"unpruned")
    def dynamic(info):
        return profile(data,info,rescue(data,info,gate,1/16,"all"),.5)[2:]
    full,all_visits=dynamic(dense)
    info=base(data,edges,cfg.plan)
    primary,visits=dynamic(info)
    reference=data["ref"][:,index]
    require(np.allclose(primary,reference[:,0],rtol=0.,atol=1e-8) and (visits==reference[:,1]).all(),"replay")
    check=match(data,edges,cfg,info)
    require(np.array_equal(info[3],check[3]),"reproduced assignment")
    static,_=profile(data,info,(info[0][end],info[2]),.5)[2:]
    reports={}
    def assess(key,v,target,counts):
        reports[key]=summarize(data,v,target,counts)
    # The full stream is a comparator without a resource gate.
    assess("full_switch_vs_original",full,orig,all_visits)
    reports["full_switch_vs_original"].pop("failures")
    assess("frozen_vs_original",primary,orig,visits)
    assess("frozen_vs_full_switch",primary,full,visits)
    assess("static_protection_vs_original",static,orig,info[2])
    assess("switch_vs_static",primary,static,visits)
    assess("base_vs_original",info[0][end],orig,info[2])
    strict=np.eye(10,dtype=bool)
    plain=match(data,strict,cfg,info)
    s,u=dynamic(plain)
    assess("rank_base_vs_original",plain[0][end],orig,plain[2])
    assess("rank_switch_vs_original",s,orig,u)
    assess("learned_base_vs_rank",info[0][end],plain[0][end],info[2])
    assess("learned_switch_vs_rank",primary,s,visits)
    random=[]
    rng=np.random.default_rng(528220)
    for _ in range(40):
        mask=strict.copy()
        for j in range(10):
            k=int(edges[j].sum())-1
            mask[j,rng.choice(np.flatnonzero(~strict[j]),size=k,replace=False)]=True
        hypothetical=match(data,mask,cfg,info)
        v,c=dynamic(hypothetical)
        random.append([summarize(data,hypothetical[0][end],orig,hypothetical[2]),
                       summarize(data,v,orig,c)])
    return dict(config=vars(cfg),metrics=reports,random=random)


def run(path,*args):
    seq,_=prepare(*args)
    edges,table=router(seq)
    data=dataset(path)
    return {name:analyze(data,edges,table,cfg,j) for j,(name,cfg) in enumerate((("main",MAIN),("alt",ALT)))}


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(*map(Path,sys.argv[1:])))+b"\n")
