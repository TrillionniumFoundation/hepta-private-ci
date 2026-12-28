"""Evaluate alternative finite proposals. Restrict outcome access to after featurization."""
from itertools import product
from pathlib import Path
import sys
import json
import numpy as np

from prefix import Q,root
from .model import HERE,COLUMNS,views,prepare,predict_file,norm,require,RULES,VALUES
from .score import dev_files,targets
from .screen import features,split,scores,frontier,assess
from ..arguments.copying import span

POLICIES = tuple(product(("guard","previous"),RULES,VALUES))
ORIGINAL = POLICIES.index(("guard","recent","primary"))


def choices(out):
    result = {}
    for i,(route,r,v) in enumerate(POLICIES):
        pair,record = out[route]
        if pair is not None:
            obj = record[r,v]
            if all(value is not None for value in obj.values()):
                key = (pair,tuple(sorted(obj.items())))
                result.setdefault(key,np.zeros(16))[i] = 1
    return result


def design(context,out,bin_score,m_score,c_score,models):
    candidates = choices(out)
    agreement = out["previous"][0]==out["guard"][0]
    samples = []
    for (pair,fields),flags in candidates.items():
        obj = dict(fields)
        base = features(context,obj,pair,agreement,bin_score,m_score,c_score,models)
        req,opt = models[-1][pair]
        n = len(candidates)
        same = sum(p==pair for p,k in candidates)
        names = sum(p==pair and dict(k).keys()==obj.keys() for p,k in candidates)
        keys = sum(len(obj.keys()&dict(k).keys()) for p,k in candidates)
        matches = sum(len(set(fields)&set(k)) for p,k in candidates)
        cells = n*max(1,len(fields))
        now = norm(context.visible[-1][1])
        mentioned = sum(k in opt and span(v,now) for k,v in fields)
        extra = [1/n,1/max(1,len(obj)),flags.mean(),same/n,names/n,keys/cells,matches/cells,
                 len(opt)>0,mentioned/max(1,len(opt)),bool(opt&obj.keys())]
        x = np.r_[base,flags,extra]
        require(len(x)==81 and np.all((0<=x)&(x<=1)),"features")
        samples.append((pair,obj,bool(flags[ORIGINAL]),x))
    return samples


def collect(repo,models):
    parts,values,support,seen,cat = models
    _,_,table,gate,heads = parts
    vectors,labels,positive,ids,groups,steps,base = [],[],[],[],[],[],[]
    files = {}
    t = 0
    for name,sha,items in dev_files(repo):
        files[name] = sha
        predictions,g,keys = predict_file(items,parts,values,support,cat)
        x,z,*_ = views(items)
        b = x@gate/Q
        l = z[:,COLUMNS["transition"]]@heads["transition"]/Q
        a,c = l@table["CM"],l@table["C"]
        options = [design(h,out,b[i],a[i],c[i],models) for i,(h,out) in enumerate(predictions)]
        truth = [y for item in items for y in targets(item)]
        positive.extend(np.bincount(g,weights=[bool(y and y[2]) for y in truth]).astype(int).tolist())
        for i,(rows,y) in enumerate(zip(options,truth,strict=True)):
            actual = {k:norm(v) for k,v in y[2]} if y else {}
            for pair,p,is_base,vec in rows:
                good = bool(y and y[:2]==pair and actual==p)
                steps.append(t+i)
                groups.append(len(ids)+g[i])
                base.append(is_base)
                vectors.append(vec)
                labels.append((good,good and bool(p),y is None,bool(y and not y[2]),
                               bool(y and any(k not in values[0] for k in actual))))
        ids.extend(keys)
        t += len(g)
    lock = json.loads((HERE.parent/"results.json").read_bytes())
    require(files==lock["files"] and root(sorted(ids))==lock["roster"],"inputs")
    y = np.asarray(labels,dtype=bool)
    require(sum(base)==5518 and y[base,0].sum()==1249 and sum(positive)==7462,"base")
    require(np.bincount(steps,weights=y[:,0]).max()==1,"multiple correct labels")
    return (np.asarray(vectors),y,np.array(groups),np.array(positive),
            np.asarray(list(map(split,ids))),np.array(steps),np.asarray(base))


def ridge(x,y,mask,steps,interact):
    if interact:
        a,b = np.triu_indices(x.shape[1])
    width = x.shape[1]+1+(len(a) if interact else 0)
    lhs = 4*np.eye(width)
    rhs = np.zeros(width)
    weights = 1/np.bincount(steps)[steps]
    def blocks(idx):
        for start in range(0,len(idx),512):
            sub = idx[start:start+512]
            v = x[sub]
            if interact:
                v = np.c_[v,v[:,a]*v[:,b]]
            yield sub,np.c_[v,np.ones(len(v))]
    for rows,v in blocks(np.flatnonzero(mask)):
        weighted = v.T*weights[rows]
        lhs += weighted@v
        rhs += weighted@y[rows,0]
    w = np.linalg.solve(lhs,rhs)
    require(np.linalg.norm(lhs@w-rhs)<1e-6,"ridge solve")
    r = np.empty(len(x))
    for rows,v in blocks(np.arange(len(x))):
        r[rows] = v@w
    return r,width


def unique_winner(values,steps):
    require(np.isfinite(values).all(),"scores")
    top = np.full(steps.max()+1,-np.inf)
    np.maximum.at(top,steps,values)
    winning = top[steps]==values
    tied = np.bincount(steps,weights=winning)[steps]>1
    return winning&~tied


def nets(take,y,g,eligible):
    return np.bincount(g,weights=take*(5*y[:,0].astype(int)-4),minlength=len(eligible))[eligible]


def report(s,winner,y,g,n,fold):
    c,h = fold=="calibrate",fold=="assess"
    calibration = winner&c[g]
    threshold,cal = frontier(s[calibration],y[calibration],n[c].sum())
    take = winner&h[g]&(s>=threshold) if threshold is not None else np.zeros(len(y),bool)
    peak = h[g]&winner
    info = assess(take[winner],y[winner],g[winner],n,h)
    _,limit = frontier(s[peak],y[peak],n[h].sum(),minimum=1,rate=.8)
    return take,dict(calibration=cal,assessment=info,oracle_threshold=limit)


def paired(a,b):
    delta = a-b
    rng = np.random.default_rng(24122693)
    n = len(delta)
    draws = np.concatenate([delta[rng.integers(0,n,(100,n))].sum(axis=1) for _ in range(100)])
    return dict(net_change=int(delta.sum()),interval=np.quantile(draws,[.025,.975]).tolist())


def compare(x,y,g,n,fold,steps,base):
    old = json.loads((HERE/"screen.json").read_bytes())["policies"]["products"]
    train,h = fold=="train",fold=="assess"
    t = train[g]
    score = np.zeros(len(x))
    score[base],_ = scores(x[base,:55],y[base],t[base],True)
    chosen,check = report(score,base,y,g,n,fold)
    require(check["assessment"]==old["assessment"] and check["calibration"]==old["calibration"],
            "baseline not reproduced")
    baseline = nets(chosen,y,g,h)
    source = np.bincount(steps,weights=base&h[g]&y[:,0])>0
    out = {}
    for name,width,mul in (("old_features",55,True),("linear",81,False),("products",81,True)):
        s,d = ridge(x[:,:width],y,t,steps,mul)
        best = unique_winner(s,steps)
        take,r = report(s,best,y,g,n,fold)
        good = np.bincount(steps,weights=best&h[g]&y[:,0])>0
        change = paired(nets(take,y,g,h),baseline)
        require(change["net_change"]==r["assessment"]["net"]-int(baseline.sum()),"net")
        r.update(width=d,corrected=int((good&~source).sum()),spoiled=int((~good&source).sum()),
                 ties=int(len(np.unique(steps[h[g]]))-best[h[g]].sum()),paired=change,
                 positive_lower=change["interval"][0]>0)
        out[name] = r
    p = out["products"]
    truth = h[g]&y[:,0]
    ceiling = int(y[h[g],1].sum())
    return dict(assessment_steps=int(len(np.unique(steps[h[g]]))),assessment_candidates=int(h[g].sum()),
                exact_possible=int(truth.sum()),possible_nonempty=ceiling,
                missed_nonempty=int(n[h].sum()-ceiling),prior=check,policies=out,
                passed=p["assessment"]["passed"] and p["positive_lower"])


if __name__=="__main__":
    repo = Path(sys.argv[1])
    result = compare(*collect(repo,prepare(repo)))
    print(json.dumps(result,indent=2,sort_keys=True,allow_nan=False))
