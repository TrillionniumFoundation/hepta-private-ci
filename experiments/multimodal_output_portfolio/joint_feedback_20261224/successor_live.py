"""Single-path CPU inference and exact-tree agreement on the same loaded parameters."""
import json
from pathlib import Path
import time
import numpy as np
import torch
import torch.nn.functional as F
from transformers import AutoConfig
from action_metrics import require
from action_fit import configure,digest,write
from successor_metrics import FEE,FIXED
from successor_fit import reload,batch
from retrieval import group


def draw(p,r):
    require(0<=r<1,'draw')
    j=int(torch.searchsorted(p.cumsum(0),p.new_tensor(r),right=True))
    require(0<=j<len(p) and float(p[j])>0,'law')
    return j


def deliver(net,q,mean,keys,valid,noise,fixed=None):
    # Only the selected first item and optional second head are processed.
    x=F.normalize(q-mean,dim=-1)
    h=net.evolve(net.stem(x.flatten()).tanh())
    mix=net.mix(h).reshape(4,4)+2*net.eye
    sim=torch.einsum('jd,tkd->tjk',x,keys)
    scale=net.scales.exp()
    def law(scores,m):
        return scores.double().masked_fill(~valid[m],-torch.inf).softmax(-1)
    def fresh(i,b):
        return (b.softmax(-1)@sim[i])*scale[1,i]
    u=net.choice(h).double().softmax(-1)
    a=draw(u,noise[0]) if fixed is None else fixed[0]
    j=0
    price=32
    ps=[None]*4
    numbers=[None]*4
    v=None
    if a:
        i=a-1
        price+=8+int(FEE[i])
        require(price+1<=64,'reserve')
        updated=mix[i]+net.extra(h).reshape(4,4)[i]
        ps[i]=law(fresh(i,updated),i)
        numbers[i]=draw(ps[i],noise[2+i])
        chosen=keys[i,numbers[i]]
        state=net.evolve((h+net.tag[i]+net.feedback(chosen)).tanh(),1)
        scores=net.revise(state).double()
        scores[a]=-torch.inf
        v=scores.softmax(-1)
        j=draw(v,noise[1]) if fixed is None else fixed[1]
        require(j!=a,'used action')
        if j:
            m=j-1
            price+=int(FEE[m])
            require(price<=64,'price')
            updated=mix[m]+net.extra(state).reshape(4,4)[m]
            ps[m]=law(fresh(m,updated)+net.affinity[m]*(keys[m]@chosen),m)
    if not j:
        price+=1
    for m in range(4):
        if ps[m] is None:
            ps[m]=law(scale[0,m]*(mix[m].softmax(-1)@sim[m]),m)
        if numbers[m] is None:
            numbers[m]=draw(ps[m],noise[2+m])
        require(bool(valid[m,numbers[m]]),'invalid key')
    return (a,j),numbers,price,u,v,ps


def replay(out,noise,fixed=None):
    d,u,p,v,s=out
    a=draw(u,noise[0]) if fixed is None else fixed[0]
    r,cost=0,33
    laws=list(d.unbind())
    second=None
    if a:
        i=a-1
        laws[i]=p[i]
        k=draw(laws[i],noise[2+i])
        second=v[i,k]
        r=draw(second,noise[1]) if fixed is None else fixed[1]
        if r:
            laws[r-1]=s[i,k,r-1]
        cost=40+int(FEE[i])+(int(FEE[r-1]) if r else 1)
    return (a,r),[draw(z,noise[2+m]) for m,z in enumerate(laws)],cost,u,second,laws


def compare(left,right):
    a,b=left[3:],right[3:]
    if left[:3]!=right[:3]:
        return 1.,False
    diffs=[(a[0]-b[0]).abs().max(),(torch.stack(a[2])-torch.stack(b[2])).abs().max()]
    if a[1] is not None:
        diffs.append((a[1]-b[1]).abs().max())
    return float(max(diffs)),True


@torch.no_grad()
def inspect(tag,net,tail,update,b):
    start=time.perf_counter()
    vec=[]
    for i in range(b.n):
        vec.append(group(tail,b.rows[4*i:4*i+4])[0] if update else b.x[i])
    q=torch.stack(vec)
    seconds=time.perf_counter()-start
    start=time.perf_counter()
    full=net(q,b.mean,b.k,b.m)
    tree=time.perf_counter()-start
    rng=np.random.default_rng(7783)
    records=[]
    diff=0.
    count=bad=0
    for i in range(b.n):
        seq=[None]*8+(FIXED if tag=='phase_update-risk' else [])
        r=tuple(t[i] for t in full)
        for fixed in seq:
            noise=rng.random(6)
            right=replay(r,noise,fixed)
            t=time.perf_counter()
            left=deliver(net,q[i],b.mean,b.k,b.m[i],noise,fixed)
            micro=(time.perf_counter()-t)*1e6
            delta,same=compare(left,right)
            count+=1
            bad+=int(not same)
            diff=max(diff,delta)
            (first,second),chosen,cost=left[:3]
            require(cost<=64 and (first,second) in FIXED,'budget')
            length=int(first!=0)+int(second!=0)
            records.append([micro,length,int(fixed is not None),cost])
    a=np.array(records)
    by_depth={}
    for k in range(3):
        x=a[a[:,1]==k,0]
        if len(x):
            by_depth[str(k)]=dict(n=len(x),median_us=float(np.median(x)),p90_us=float(np.quantile(x,.9)))
    ordinary=a[a[:,2]==0]
    return dict(replays=count,mismatch=bad,max_error=diff,
            calls=np.bincount(ordinary[:,1].astype(int),minlength=3).tolist(),
            mean_fee_units=float(np.mean(ordinary[:,3])),by_depth=by_depth,
            suffix_seconds=seconds,full_tree_seconds=tree)


def run(model,features,events,dest,frozen,report):
    configure()
    cfg=AutoConfig.from_pretrained(str(model),local_files_only=True,trust_remote_code=False).text_config
    fit=json.loads(frozen.read_bytes())
    b=batch(features,events,batch(features,events).mean)
    stats={}
    for tag,info in fit['fit'].items():
        net,tail,up=reload(tag,cfg,dest/(tag+'.pt'),info)
        stats[tag]=inspect(tag,net,tail,up,b)
        print(tag,stats[tag]['mismatch'],stats[tag]['max_error'],flush=True)
    write(report,dict(frozen=digest(frozen),n=b.n,results=stats))
    require(all(v['mismatch']==0 and v['max_error']<1e-5 for v in stats.values()),'live agreement')


if __name__=='__main__':
    import sys
    run(*(Path(x) for x in sys.argv[1:]))
