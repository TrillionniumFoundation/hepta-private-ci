"""Integer coordinate editing with deterministic offline feedback. Disjoint copies and empty-set handling."""
from pathlib import Path
import json,hashlib,sys
import numpy as np
import venue_sensor as v
import venue_dev as d

CAP=12
BASE=v.INITIAL
STEPS=12
def guard(ok,s):
    if not ok:raise ValueError(s)


def build(rows):
    # Represent a candidate set without padding. Insert a zero abstain option giving the <=0 cutoff.
    starts=[];x=[];y=[];keys=[];source=[];before=[];available=[];issued=[]
    for src,lang,n,sent,old,valid,present,opts in rows:
        guard(len(opts)<=64,"increase requires a new VM profile")
        starts.append(len(x));keys.append(src+"_"+lang);before.append(old);available.append(valid);issued.append(sent)
        source.append((src,lang,n))
        for match,feat in opts:
            x.append(feat);y.append(match)
        x.append([0]*len(BASE));y.append(False)
    return dict(x=np.array(x,np.int32),y=np.array(y,bool),pos=np.array(starts),group=np.array(keys),
                prev=np.array(before),possible=np.array(available),issued=np.array(issued),source=source)


def correct(data,s):
    start=data["pos"]
    hit=np.where(data["y"],s,-100000)
    miss=np.where(data["y"],-100000,s)
    return np.maximum.reduceat(hit,start)>np.maximum.reduceat(miss,start)


def measure(data,z):
    p=data["prev"]
    def report(a):
        return dict(total=int(a.sum()),old=int((a&p).sum()),right=int((a&z).sum()),ceiling=int((a&data["possible"]).sum()),
                    fixed=int((a&z&~p).sum()),lost=int((a&p&~z).sum()),
                    previous_offers=int((a&data["issued"]).sum()),same_offers_right=int((a&z&data["issued"]).sum()))
    g=data["group"]
    return {k:report(g==k) for k in sorted(set(g))}


def path(data,active,seed=BASE,theta=True,mask=()):
    x=data["x"].copy()
    if mask:
        x[:,[v.FEATURES.index(k) for k in mask]]=0
    p=data["prev"]
    masks=[active&(data["group"]==g) for g in sorted(set(data["group"]))]
    masks=[m for m in masks if m.any()]
    regs=np.array(seed,dtype=np.int32)
    # First remove negative subgroup utility. Individual examples have equal weight, with an extra price for losses.
    def quality(z):
        r=[int(np.count_nonzero(z&m))-int(np.count_nonzero(p&m))-2*int(np.count_nonzero(p&m&~z)) for m in masks]
        return (sum(min(0,q) for q in r),sum(r),int(z[active].sum()))
    trace=[]
    def checkpoint():
        score=x@regs
        z=correct(data,score)
        trace.append(dict(objective=quality(z),w=regs.tolist(),summary=measure(data,z)))
        return score,z
    trials=0
    for step in range(STEPS):
        score,z=checkpoint()
        incumbent=quality(z)
        target=None
        for i,old in enumerate(regs):
            if not theta and v.FEATURES[i].startswith("theta_"):
                continue
            for val in range(-CAP,CAP+1):
                if old==val:continue
                probe=score+(val-old)*x[:,i]
                result=correct(data,probe)
                trials+=1
                q=quality(result)
                rank=q+(-abs(val-old),-i,-val)
                if q>incumbent and (target is None or rank>target[0]):
                    target=(rank,i,val)
        if target is None:break
        _,i,val=target
        trace[-1].update(edit=dict(field=v.FEATURES[i],before=int(regs[i]),after=val))
        regs[i]=val
    else:
        checkpoint()
    return dict(path=trace,trials=trials,zeroed=list(mask),theta_available=theta,stagnated="edit" not in trace[-1] and len(trace)<=STEPS)


def run(root):
    data=build(list(d.rows(root)))
    keys=data["group"]
    public=np.char.startswith(keys,"public_")
    dev=np.ones(len(keys),bool)
    # Start a second arm from the parent-copy indicator. It has no lexical prior except exact old identity.
    preserve=tuple(1 if k=="parent" else 0 for k in v.FEATURES)
    results=dict(prior=path(data,dev),protected=path(data,dev,preserve),no_theta=path(data,dev,preserve,False),
                 transfer=path(data,public,preserve),reverse=path(data,~public,preserve))
    for name,mask in (("flat",("theta_fast","theta_slow")),("fast",("theta_slow",)),("slow",("theta_fast",))):
        results[name]=path(data,dev,mask=mask)
    guard(all(len(a["path"][-1]["w"])==len(v.FEATURES) for a in results.values()),"weights")
    return dict(features=v.FEATURES,cases=len(keys),rows=len(data["y"])-len(keys),cap=CAP,
                outcomes=results,production=False,device_actions=0)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True))
