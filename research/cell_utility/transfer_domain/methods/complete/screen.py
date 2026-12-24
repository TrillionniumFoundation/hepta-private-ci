"""Disjoint quality ranking. Candidate scoring has no access to the teacher response."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
import numpy as np

from prefix import Q,root
from ..arguments.copying import span
from ..arguments.values import predict
from .model import HERE,COLUMNS,views,prepare,predict_file,norm,require
from .score import dev_files,targets,MAIN


def split(key):
    digest = hashlib.sha256(("screen-v1/"+key).encode("ascii")).digest()
    k = int.from_bytes(digest[:4],"little")%5
    return "train" if k<2 else "calibrate" if k==2 else "assess"


def gap(row):
    a,b = np.partition(row,-2)[-2:]
    return float(np.clip(b-a,0,1))


def features(context,proposal,pair,agreement,binary,a,c,models):
    parts,values,(support,freq),_,catalogue = models
    service,method = pair
    train,dev,*_ = parts
    j = dev.index(pair)
    req,opt = catalogue[pair]
    multiplicity = sum(k==method for s,k in dev)
    previous = context.prior[-1][:2] if context.prior else None
    visible = [norm(text) for _,text in context.visible]
    past = {norm(v) for _,_,r in context.prior for _,v in r}
    match = predict(context,service,method,sorted(proposal),values)
    evidence = []
    for k,v in sorted(proposal.items()):
        choices = values[0].get(k,{})
        evidence.append([int(span(v,visible[-1])),int(any(span(v,t) for t in visible)),
            int(v in past),int(v in choices),int(match[k]["ridge"]==v),
            int(match[k]["literal"]==v),int(match[k]["backoff"]==v),
            int(match[k]["carry_ridge"]==v),support[method,k]/max(freq[method],1),
            choices.get(v,0)/max(sum(choices.values()),1),min(len(v),8)/8])
    fields = np.asarray(evidence) if evidence else np.zeros((1,11))
    base = [gap(binary),gap(a),fields[:,0].mean(),gap(c),a[j]>=a.max(),c[j]>=c.max(),
        np.argmax(a)==np.argmax(c),agreement,1/multiplicity,pair in train,method in freq,
        previous is not None,previous==pair,bool(previous and previous[0]==service),
        min(len(context.prior),8)/8,min(len(context.visible),32)/32,
        len(req)/8,len(opt)/8,len(proposal)/16,not proposal,freq[method]/50623,
        (len(proposal)-len(req))/max(len(opt),1)]
    x = np.r_[base,fields.mean(axis=0),fields.min(axis=0),fields.max(axis=0)]
    require(np.all((x>=0)&(x<=1)),"out-of-profile quality feature")
    return x


def gather(repo,models):
    parts,values,support,seen,cat = models
    _,_,table,gate,heads = parts
    ids,group,vectors,labels,positive = [],[],[],[],[]
    files = {}
    for name,sha,items in dev_files(repo):
        files[name] = sha
        predictions,g,keys = predict_file(items,parts,values,support,cat)
        x,z,*_ = views(items)
        b = x@gate/Q
        l = z[:,COLUMNS["transition"]]@heads["transition"]/Q
        a,c = l@table["CM"],l@table["C"]
        rows = []
        for i,(history,out) in enumerate(predictions):
            pair,options = out["guard"]
            if pair is None:
                continue
            p = options["recent","primary"]
            if any(v is None for v in p.values()):
                continue
            vec = features(history,p,pair,out["previous"][0]==pair,b[i],a[i],c[i],models)
            rows.append((i,pair,p,vec))
        # Score candidate and form every feature before consulting labels.
        truth = [y for item in items for y in targets(item)]
        nonempty = [int(bool(t and t[2])) for t in truth]
        positive.extend(np.bincount(g,weights=nonempty).astype(int).tolist())
        for i,pair,p,vec in rows:
            t = truth[i]
            good = bool(t and t[:2]==pair and {k:norm(v) for k,v in t[2]}==p)
            group.append(len(ids)+g[i])
            vectors.append(vec)
            labels.append((good,good and bool(p),t is None,
                bool(t and not t[2]),bool(t and any(k not in values[0] for k,_ in t[2]))))
        ids.extend(keys)
    lock = json.loads((HERE.parent/"results.json").read_bytes())
    require(files==lock["files"] and root(sorted(ids))==lock["roster"],"groups")
    base = json.loads((HERE/"results.json").read_bytes())["stats"][MAIN]
    y = np.asarray(labels,dtype=bool)
    require([int(v) for v in y.sum(axis=0)[:3]]==[base["full"],base["nonempty"],
        base["complete_extra"]] and len(y)==base["complete_proposals"] and
        sum(positive)==7462,"proposal mismatch")
    return np.asarray(vectors),y,np.array(group),np.array(positive),np.asarray(list(map(split,ids)))


def scores(x,truth,train,products):
    if products:
        a,b = np.triu_indices(x.shape[1])
        x = np.c_[x,x[:,a]*x[:,b]]
    x = np.c_[x,np.ones(len(x))]
    t = x[train]
    w = np.linalg.solve(t.T@t+4*np.eye(t.shape[1]),t.T@truth[train,0])
    return x@w,len(w)


def frontier(score,y,actual,minimum=30,rate=.85):
    require(np.isfinite(score).all() and actual>0,"ill-defined envelope")
    if not len(score):
        return None,dict(proposals=0,max_recall=0.)
    order = np.argsort(-score,kind="stable")
    end = np.r_[score[order][:-1]!=score[order][1:],True]
    count = np.arange(1,len(order)+1)
    hits = np.cumsum(y[order,0])
    recall = np.cumsum(y[order,1])/actual
    ok = end&(count>=minimum)&(hits/count>=rate)
    if not ok.any():
        return None,dict(proposals=0,max_recall=0.)
    j = np.flatnonzero(ok)[-1]
    return float(score[order[j]]),dict(proposals=int(j+1),max_recall=float(recall[j]))


def assess(take,y,g,actual,eligible):
    n = len(actual)
    by_group = np.stack([np.bincount(g,weights=w,minlength=n) for w in
             (take,take&y[:,0],take&y[:,1])]+[actual],axis=1)[eligible].astype(int)
    offered,correct,matched,total = map(int,by_group.sum(axis=0))
    rng = np.random.default_rng(24122693)
    draws = np.empty((10000,2))
    for j in range(0,len(draws),100):
        a,b,c,d = by_group[rng.integers(0,len(by_group),(100,len(by_group)))].sum(axis=1).T
        draws[j:j+100] = np.c_[b/np.maximum(a,1),c/np.maximum(d,1)]
    lo = np.quantile(draws,.025,axis=0)
    wrong = offered-correct
    base = y[eligible[g],0]
    point = correct/max(offered,1)>=.8 and matched/total>=.1
    return dict(proposals=offered,withheld=len(base)-offered,correct=correct,wrong=wrong,
        empty_truth=int((take&y[:,3]).sum()),unknown_truth=int((take&y[:,4]).sum()),
        extra=int((take&y[:,2]).sum()),nonempty=matched,actual_nonempty=total,
        precision=correct/max(offered,1),recall=matched/total,lower=lo.tolist(),
        net=correct-4*wrong,random_net=float(offered*(5*base.mean()-4)),
        point=point,passed=bool(point and lo[0]>=.8 and lo[1]>=.1))


def run(repo):
    x,y,g,n,fold = gather(repo,prepare(repo))
    masks = {k:fold==k for k in ("train","calibrate","assess")}
    t,c,h = [masks[k][g] for k in ("train","calibrate","assess")]
    ranking = {"simple":(x[:,:3].mean(axis=1),3),"linear":scores(x,y,t,False),
               "products":scores(x,y,t,True)}
    data = {}
    for name,(score,width) in ranking.items():
        cut,cal = frontier(score[c],y[c],n[masks["calibrate"]].sum())
        take = h&(score>=cut) if cut is not None else np.zeros(len(h),dtype=bool)
        info = assess(take,y,g,n,masks["assess"])
        _,limit = frontier(score[h],y[h],n[masks["assess"]].sum(),minimum=1,rate=.8)
        data[name] = dict(width=width,calibration=cal,assessment=info,oracle_threshold=limit)
    roster = {k:dict(dialogues=int(m.sum()),proposals=int(m[g].sum()),
                    nonempty=int(n[m].sum()),correct=int(y[m[g],0].sum())) for k,m in masks.items()}
    return dict(parts=roster,policies=data,passed=data["products"]["assessment"]["passed"])


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2,allow_nan=False))
