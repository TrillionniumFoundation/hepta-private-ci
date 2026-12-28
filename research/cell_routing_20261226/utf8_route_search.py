"""Post-hoc prefix pruning search on the recorded scores, no new validation claim."""
from collections import defaultdict
from itertools import product
from pathlib import Path
import sys
import numpy as np
from massive_panel import LANG,body,require


def load(path):
    histories=[]
    truth=[]
    expected=[]
    bytecount=[]
    groups=defaultdict(list)
    for part in ("test","dev","b"):
        with np.load(path/(part+".npz"),allow_pickle=False) as f:
            require(f["grid"].tolist()==list(range(2,33,2)),"checkpoints")
            for i,(n,clean) in enumerate(zip(f["n"],f["keep"],strict=True)):
                labels=["b"] if part=="b" else [LANG[i%10],"old" if i%10<4 else "new"]
                for label in labels:
                    k=part+"/"+label
                    groups[k].append(len(bytecount)+i)
                    if clean:
                        groups["clean/"+k].append(len(bytecount)+i)
            histories.append(f["data"])
            truth.extend(f["full"])
            expected.extend(f["sparse"])
            bytecount.extend(f["n"])
    h=np.concatenate(histories)
    n=np.array(bytecount)
    require(h.shape==(len(n),17,11) and len(n)==8020 and len(groups)==50,"panel")
    p=h[:,:16,1:].transpose(1,0,2).copy()
    partial=p+(h[:,-1:,0]-h[:,:16,0]).T[:,:,None]
    full=h[:,-1,1:]
    columns={k:(np.array(v),n[v].sum()) for k,v in groups.items()}
    return n,columns,np.array(truth),np.array(expected),p,partial,full


def prune(n,p,partial,full,plan):
    active=np.ones(full.shape,dtype=bool)
    result=full.copy()
    count=n*10
    for k,cap,delta in plan:
        j=k//2-1
        loss=np.where(active,p[j],np.inf)
        winner=loss.min(axis=1,keepdims=True)
        survive=(loss<=winner+delta)
        if cap<10:
            # Stable rank among ten candidates. Dead candidates always sort last.
            ranks=np.argsort(np.argsort(loss,axis=1,kind="stable"),axis=1,kind="stable")
            survive &= ranks<cap
        remove=active&~survive&(n>k)[:,None]
        result[remove]=partial[j][remove]
        count-=(n-k)*remove.sum(axis=1)
        active &= ~remove
    low=result.min(axis=1)
    q=low-np.log2(np.mean(np.exp2(low[:,None]-result),axis=1))
    require((count>=n).all() and (count<=n*10).all(),"budget")
    return q,count


def describe(args,plan):
    n,g,full,fixed,p,a,t=args
    q,c=prune(n,p,a,t,plan)
    delta=q-full
    profiles={k:[float(c[i].sum()/m/10),float(delta[i].sum()/m)] for k,(i,m) in g.items()}
    time=max(v[0] for v in profiles.values())
    err=max(v[1] for v in profiles.values())
    require(np.isfinite([time,err]).all(),"finite")
    failed=sum(int(x>.5 or y>.02)for x,y in profiles.values())
    return dict(plan=plan,worst=[time,err],pooled=[float(c.sum()/(10*n.sum())),
                float(delta.sum()/n.sum())],fails=failed),profiles


def configs():
    yield [(8,2,99999)]
    for k,cap in product((6,8,10,12,14,16),(1,2,3,4)):
        if (k,cap)!=(8,2):
            yield [(k,cap,99999)]
    for k,delta,cap in product((2,4,6,8), (1.,2.,3.,4.,5.,6.,8.,10.,12.),(4,6,8,10)):
        for step in (4,8):
            yield [(j,cap,delta)for j in range(k,33,step)]
    for k,cap,late,finish,delta in product((4,6,8),(4,6,8,10),(10,14,18),(1,2,3),(2.,4.,6.,8.)):
        yield [(k,cap,delta),(late,finish,delta),(late+8,1,delta)]


def diagnostics(args):
    n,g,full,fixed,p,a,t=args
    q,c=prune(n,p,a,t,[(8,2,99999)])
    require(abs(q-fixed).max()<1e-8,"fixed")
    missed=(np.argsort(p[3],axis=1,kind="stable")[:,:2]!=t.argmin(axis=1)[:,None]).all(axis=1)
    output={}
    for k,(i,m) in g.items():
        losses=(fixed-full)[i]
        hit=~missed[i]
        output[k]=[int(hit.sum()),int((~hit).sum()),float(losses[hit].sum()/m),
                   float(losses[~hit].sum()/m),float(losses.max())]
    return output


def run(path):
    args=load(path)
    initial=diagnostics(args)
    results=[describe(args,z)[0] for z in configs()]
    valid=[r for r in results if not r["fails"]]
    quality=min((r for r in results if r["worst"][0]<=.5),key=lambda v:v["worst"][1])
    fast=min((r for r in results if r["worst"][1]<=.02),key=lambda v:v["worst"][0],default=None)
    selected=min(valid,key=lambda v:(v["pooled"][0],v["worst"][1])) if valid else quality
    solutions={}
    for name,row in (("best",selected),("quality",quality),("fast",fast)):
        if row:
            solutions[name]=dict(meta=row,profiles=describe(args,row["plan"])[1])
    frontier=[]
    for row in sorted(results,key=lambda r:r["worst"]):
        if not frontier or row["worst"][1]<frontier[-1]["worst"][1]:
            frontier.append(row)
    return dict(configs=len(results),passing=len(valid),attribution=initial,frontier=frontier,
                selected=solutions)


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(Path(sys.argv[1])))+b"\n")
