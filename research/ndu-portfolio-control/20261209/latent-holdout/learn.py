"""Cross-fit live encoder decisions with disjoint latent configuration supports."""
import argparse
from collections import Counter
from fractions import Fraction
import hashlib
import itertools
import json
from pathlib import Path

import numpy as np

ARMS=("original","linear","gaussian")
PRICE_R=(0,.002,.01,.05,.125,.5,2,8)
PRICE_C=(0,.00001,.0001,.001)
COST=np.repeat([65.,140.,155.],3)
REF=4


def load(p):
    return json.loads(p.read_bytes())


def write(p,x):
    with p.open("x") as f:
        json.dump(x,f,sort_keys=True,separators=(",",":"))
        f.write("\n")


def feature(context,mask):
    return np.r_[np.asarray(context,dtype=float),[int(bool(mask & (1<<k))) for k in range(4)]]


def fit(x,y,w,kind):
    p=w/w.sum()
    center=p@x
    sd=np.sqrt(p@((x-center)**2))
    sd=np.where(sd<1e-12,1.,sd)
    z=(x-center)/sd
    mu=p@y
    m={"kind":kind,"center":center.tolist(),"scale":sd.tolist(),"intercept":mu.tolist()}
    if kind=="linear":
        beta=np.linalg.solve(z.T@(p[:,None]*z)+.1*np.eye(z.shape[1]),z.T@(p[:,None]*(y-mu)))
    else:
        sq=((z[:,None,:]-z[None,:,:])**2).sum(2)
        bw=float(np.median(sq[sq>0]))
        kernel=np.exp(-sq/(2*bw))
        km=kernel@p;grand=p@km
        kc=kernel-km[:,None]-km[None,:]+grand
        beta=np.linalg.solve(kc+.01*np.diag(1/p),y-mu)
        m.update(reference=z.tolist(),probability=p.tolist(),squared_bandwidth=bw,mean=km.tolist(),grand=float(grand))
    m["weights"]=beta.tolist()
    return m


def output(model,x):
    z=(x-np.array(model["center"]))/np.array(model["scale"])
    if model["kind"]=="gaussian":
        sq=((z[:,None,:]-np.asarray(model["reference"])[None,:,:])**2).sum(2)
        k=np.exp(-sq/(2*model["squared_bandwidth"]))
        z=k-(k@np.array(model["probability"]))[:,None]-np.array(model["mean"])[None,:]+model["grand"]
    return z@np.asarray(model["weights"])+np.array(model["intercept"])


def choose(rule,x):
    if rule["type"]=="reference":
        return np.full(len(x),REF,dtype=int)
    return from_scores(output(rule["model"],x),rule["risk_price"],rule["credit_price"])


def from_scores(y,r,c):
    return np.argmin(y[:,:9]+r*y[:,9:]+c*(COST-65),axis=1)


def mean(data,idx,q,w):
    return np.average(data[idx,q],axis=0,weights=w[idx])


def main(rows_path,support_path,out):
    out.mkdir(exist_ok=False)
    rows=load(rows_path);support=load(support_path)
    assert len(rows)==len(support["groups"])==560
    masks=np.array([r["mask"] for r in rows])
    weights=np.array([float(Fraction(*map(int,r["prior"]))) for r in rows])
    assert abs(weights.sum()-1)<1e-12
    groups=[]
    for r,(h,states) in zip(rows,support["groups"]):
        assert h==r["public_sha256"] and states and len(set(states))==len(states)
        groups.append(set(states))
    ids=set.union(*groups);assert ids==set(range(64))
    order=sorted(ids,key=lambda v:hashlib.sha256(("hepta-hidden-config-456586-v1|"+str(v)).encode()).digest())
    configs=[set(order[k::4]) for k in range(4)]
    # Determine whether all public tensors can be put in latent-disjoint folds without exclusions.
    components=[{i} for i in ids]
    for g in groups:
        linked=[v for v in components if not v.isdisjoint(g)]
        components=[v for v in components if v.isdisjoint(g)]+[set.union(*linked)]
    x=np.stack([feature(r["encoder_initial"],r["mask"]) for r in rows])
    a=np.array([[[o[k] for k in ("W","R","C","NLL")] for o in r["options"]] for r in rows])
    y=np.hstack((a[:,:,0],a[:,:,1]))
    assert all(np.allclose(a[i,:,2],COST) for i in range(560))
    preds={};folds=[]
    for k in range(4):
        tec=configs[k];dvc=configs[(k+1)%4];trc=ids-tec-dvc
        tr,dv,te=(np.array([i for i,g in enumerate(groups) if g<=ss],dtype=int) for ss in (trc,dvc,tec))
        assert min(map(len,(tr,dv,te)))>0
        assert set.union(*(groups[i] for i in tr)).isdisjoint(set.union(*(groups[i] for i in te)))
        ref={"type":"reference"}
        rules={"original":ref}
        cap=mean(a,dv,np.full(len(dv),REF),weights)
        selections={}
        for tag in ARMS[1:]:
            model=fit(x[tr],y[tr],weights[tr],tag)
            ydev=output(model,x[dv])
            candidates=[(cap[0],0,ref)];total=0
            for j,(r,c) in enumerate(itertools.product(PRICE_R,PRICE_C),1):
                q=from_scores(ydev,r,c)
                m=mean(a,dv,q,weights)
                if m[1]<=cap[1]+1e-12 and m[2]<=cap[2]+1e-12:
                    total+=1
                    candidates.append((m[0],j,{"type":"predicted","model":model,"risk_price":r,"credit_price":c}))
            w_,j,rule=min(candidates,key=lambda z:(z[0],z[1]))
            rules[tag]=rule
            selections[tag]={"chosen_candidate":j,"feasible":total+1,"dev_inverse":w_}
        for ii,i in enumerate(te):
            assert int(i) not in preds
            preds[int(i)]={"index":int(i),"public_sha256":rows[i]["public_sha256"],"group":rows[i]["group"],
                           "mask":int(masks[i]),"fold":k,"choices":{tag:int(choose(rule,x[i:i+1])[0]) for tag,rule in rules.items()}}
        folds.append({"fold":k,"fit_config":sorted(trc),"dev_config":sorted(dvc),"test_config":sorted(tec),
                      "fit":tr.tolist(),"dev":dv.tolist(),"test":te.tolist(),"selection":selections,"rules":rules})
    test=np.array(sorted(preds));summaries={}
    for tag in ARMS:
        q=np.array([preds[i]["choices"][tag] for i in test])
        w,r,c,nll=mean(a,test,q,weights)
        summaries[tag]={"U":1/w,"W":w,"R":r,"credits":c,"NLL":nll,"choices":np.bincount(q,minlength=9).tolist()}
    write(out/"PARAMETERS.json",{"folds":folds})
    write(out/"FROZEN.json",[preds[i] for i in test])
    receipt={"rows_sha256":hashlib.sha256(rows_path.read_bytes()).hexdigest(),
             "support_sha256":hashlib.sha256(support_path.read_bytes()).hexdigest(),
             "components":[sorted(g) for g in sorted(components,key=min)],"source_groups":len(rows),
             "retained":len(test),"retained_prior":float(weights[test].sum()),
             "retained_masks":{str(m):int((masks[test]==m).sum()) for m in range(1,16)},
             "fold_populations":[[len(f[x]) for x in ("fit","dev","test")] for f in folds],
             "arms":summaries}
    write(out/"OOF.json",receipt)
    print(json.dumps(receipt),flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for p in ["opportunities","support","output"]:
        parser.add_argument(p,type=Path)
    args=parser.parse_args()
    main(args.opportunities,args.support,args.output)
