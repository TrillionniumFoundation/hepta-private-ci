"""Rebuild in reverse order and give every task exactly one testing weight."""
import sys
import json
from pathlib import Path
import numpy as np

from learn import HERE,channels,fingerprint,require,sha,train,write
sys.path.insert(0,str(HERE.parent/"variation"))
from scale import counts


def decisions(x,key,params,widths):
    require(len(x)==len(key))
    scores = {}
    for name,fit in params.items():
        if name=="bp":
            w,u,v = fit
            scores[name] = x@w+np.maximum(x@u,0)@v
        elif name in ("current","memory"):
            scores[name] = x[:,:len(fit)]@fit
        else:
            ix,w = fit
            z,_ = channels(x,widths,key if name=="plus" else None)
            scores[name] = z[:,ix]@w
    return scores


def assess(panel,widths,original):
    p,x,key,_,_,identity,models = panel
    group = np.unique(identity,axis=0,return_inverse=True)[1].ravel()
    seen = np.zeros(len(p.y),dtype=int)
    pred = {}
    for keep,params in models:
        seen[keep] += 1
        vals = decisions(x[keep],key[keep],params,widths)
        for name,z in vals.items():
            require(np.isfinite(z).all())
            pred.setdefault(name,np.full(len(keep),-1))[keep] = z.argmax(axis=1)
    require((seen==1).all() and all(np.all(z>=0) for z in pred.values()))
    def metrics(mask):
        return {k:counts(z[mask],p.y[mask],group[mask]) for k,z in pred.items()}
    summary = metrics(seen==1)
    require(summary["current"]==original["all"]["bits"])
    result = dict(all=summary,digest={k:fingerprint(z) for k,z in pred.items()},
                  sources=[metrics(p.source==i) for i in range(4)],
                  folds=[metrics(keep) for keep,_ in models])
    for key in ("folds","sources"):
        for k,r in summary.items():
            require(all(sum(item[k][t] for item in result[key])==v for t,v in r.items()))
    result["tasks"] = []
    correct = {k:z==p.y for k,z in pred.items()}
    exact = {k:np.bincount(group,weights=~z)==0 for k,z in correct.items()}
    for g in np.unique(p.group):
        ix = (p.group==g)
        trials = np.unique(group[ix])
        result["tasks"].append(dict(index=int(g),rows=int(ix.sum()),trials=len(trials),
           steps={k:int(v[ix].sum()) for k,v in correct.items()},
           complete={k:int(v[trials].sum()) for k,v in exact.items()}))
    def contrast(values,a,b):
        z,r = values[a],values[b]
        return dict(added=int((z&~r).sum()),lost=int((r&~z).sum()),shared=int((r&z).sum()))
    result["paired"] = {k:dict(step=contrast(correct,"main",k),full=contrast(exact,"main",k))
                        for k in pred if k!="main"}
    def no_worse(k):
        return all(summary["main"][tag]>=summary[k][tag] for tag in ("correct","exact")) and (
            summary["main"]["selected"]>summary[k]["selected"] and
            result["sources"][3]["main"]["correct"]>=result["sources"][3][k]["correct"])
    result["quality"] = all(map(no_worse,("memory","bp")))
    return result


def main(root,folder):
    config,clock,table,net,widths = train(root,folder,True)
    require(config==json.loads((HERE/"connect.json").read_bytes()))
    original = json.loads((HERE.parent/"variation/var_eval.json").read_bytes())
    doc = dict(pins={k:sha(HERE/k) for k in ("connect.json","evaluate.py","../variation/var_eval.json")})
    previous = json.loads((HERE/"connect_time.json").read_bytes())
    for domain,panel in table.items():
        result = assess(panel,widths,original[domain])
        result["faster"] = [[fold["main"]["training"][0]<fold["bp"]["until"][0]
                              for fold in trial[domain]["folds"]] for trial in (previous,clock)]
        doc[domain] = result
    write(root/"connect_eval.json",doc)
    write(root/"connect_repeat.json",clock)


if __name__=="__main__":
    main(*[Path(p).resolve() for p in sys.argv[1:]])
