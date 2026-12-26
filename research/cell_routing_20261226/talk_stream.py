"""Delayed whole-dialogue feedback. No fitting or thresholds can access future labels."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_info

from dialogue_eval import rates
from lexical_eval import frozen
from lexical_fit import predict
from moment import evaluate
from moment_eval import recover
from prefix import HERE,require
from talk_eval import panel,score

ANCHORS = {"spectral":"scaled_spectral_relu_joint","bp":"bp","logistic":"logistic512"}
LOCKS = ("TALK_STREAM_PLAN.md","TALK_STREAM_MATH.md","talk_stream.py","talk_eval.py","talk_results.json",
         "moment_eval.py","lexical_eval.py","dialogue_data.py","dialogue_eval.py")
SEED = 52831


def signals(work,x):
    report,par = frozen(work)
    source = {k:(predict(k,x,par[k,"picked"]),info["chosen"]["threshold"]/100)
              for k,info in report.items()}
    for k,(models,kind,t) in recover(work).items():
        source[k] = evaluate(x,models,kind),t/100
    return source


def ranking(y,score):
    pos = score[y==1]
    neg = score[y==0]
    require(len(pos)*len(neg)>0 and np.isfinite(score).all(),"support")
    half = int(2*(pos[:,None]>neg).sum()+(pos[:,None]==neg).sum())
    denom = 2*len(pos)*len(neg)
    best = max([denom//2]+[int((pos>=v).sum())*len(neg)+int((neg<v).sum())*len(pos)
                           for v in np.unique(score)])
    return dict(auc_twice_pairs=half,threshold_numerator=best,denominator=denom,
                auc=half/denom,threshold_ceiling=best/denom)


def matrices(x,signals):
    a = {}
    for key,name in ANCHORS.items():
        s,t = signals[name]
        u = np.clip(.5+s-t,0,1)
        require(np.array_equal(u>=.5,s>=t),"prior")
        a[key] = u
    raw = (x@x.T).toarray()
    lengths = np.sqrt(np.diag(raw))
    norm = raw/np.outer(lengths,lengths)
    n = len(raw)
    h = np.column_stack([np.ones(n)]+[2*v-1 for v in a.values()])
    linear = h@h.T/4
    kernels = {"offset":np.full_like(raw,.25),"words":raw/4,"unit":norm}
    models = {k:(v,np.full(n,.5)) for k,v in {**kernels,"scores":linear,"sum":norm+linear}.items()}
    for name,prior in a.items():
        for k,v in kernels.items():
            models[name+"_"+k] = v,prior
    return models


class Incremental:
    def __init__(self):
        self.m = np.empty((0,0))
        self.alpha = np.empty(0)

    def predict(self,cross,prior):
        return prior+cross@self.alpha

    def release(self,cross,block,prior,truth):
        u = self.m@cross.T
        schur = np.eye(len(truth))+block-cross@u
        r = truth-self.predict(cross,prior)
        z = np.linalg.solve(schur,np.eye(len(truth)))
        v = z@r
        uz = u@z
        m = np.empty((len(self.alpha)+len(truth),)*2)
        size = len(self.alpha)
        m[:size,:size] = self.m+uz@u.T
        m[:size,size:] = -uz
        m[size:,:size] = -uz.T
        m[size:,size:] = z
        self.alpha = np.concatenate([self.alpha-u@v,v])
        self.m = .5*(m+m.T)

    def drop_first(self,n):
        require(0<n<=len(self.alpha),"delete")
        s = self.m[:n,:n]
        lower = self.m[n:,:n]
        corr = np.linalg.solve(s,lower.T).T
        self.alpha = self.alpha[n:]-corr@self.alpha[:n]
        self.m = self.m[n:,n:]-corr@lower.T
        self.m = .5*(self.m+self.m.T)


def sequence(y,g,rows,k,p,order):
    sizes = [len(rows[j]) for j in order]
    ids = np.concatenate([rows[j] for j in order])
    require(np.array_equal(np.sort(ids),np.arange(len(y))),"partition")
    gram = k[np.ix_(ids,ids)]
    priors = p[ids]
    feedback = np.empty_like(priors)
    model = Incremental()
    preds = np.empty_like(priors)
    bound = 0.
    flip = 0
    cursor = 0
    for length in sizes:
        end = cursor+length
        cross = gram[cursor:end,:cursor]
        block = gram[cursor:end,cursor:end]
        bias = priors[cursor:end]
        new = model.predict(cross,bias)
        preds[ids[cursor:end]] = new
        if cursor:
            solution = np.linalg.solve(gram[:cursor,:cursor]+np.eye(cursor),feedback[:cursor])
            verify = bias+cross@solution
            bound = max(bound,float(np.abs(new-verify).max()))
            flip += int(((new>=.5)!=(verify>=.5)).sum())
        # These are the only labels read before a subsequent prediction.
        current = y[ids[cursor:end]]
        feedback[cursor:end] = current-bias
        model.release(cross,block,bias,current)
        cursor = end
    fresh = np.linalg.solve(np.eye(cursor)+gram,feedback)
    final = float(np.max(np.abs(fresh-model.alpha)))
    h = sizes[0]
    model.drop_first(h)
    a = gram[h:,h:]+np.eye(cursor-h)
    reference = np.linalg.solve(a,feedback[h:])
    err = float(np.max(np.abs(model.alpha-reference)))
    scores = gram[:,h:]@model.alpha+priors
    control = gram[:,h:]@reference+priors
    removed = int(((scores>=.5)!=(control>=.5)).sum())
    require(max(err,final,bound)<1e-8,"prefix or withdrawal residual")
    z = preds>=.5
    full = score(z,y,g)
    partial = []
    for start,limit in ((0,8),(8,32),(32,len(sizes))):
        subset = ids[sum(sizes[:start]):sum(sizes[:limit])]
        partial.append(rates(y[subset],z[subset])["balanced"] if len(set(y[subset]))==2 else None)
    return dict(metrics=full,stages=partial,bound=bound,flips=flip,final=final,removed=err,
                removed_flips=removed)


def spread(values):
    a = [v for v in values if v is not None]
    if not a:
        return None
    return dict(n=len(a),mean=float(np.mean(a)),low=float(min(a)),high=float(max(a)),
                median=float(np.median(a)))


def summarize(runs):
    out = dict(prefix_max=max(r["bound"] for r in runs),prefix_flips=sum(r["flips"] for r in runs),
               final_max=max(r["final"] for r in runs),withdraw_max=max(r["removed"] for r in runs),
               withdraw_flips=sum(r["removed_flips"] for r in runs),
               stages=[spread([r["stages"][i] for r in runs]) for i in range(3)])
    for i,key in enumerate(("false_call","miss","balanced","perfect")):
        out[key] = spread([r["metrics"][i] for r in runs])
    return out


def main(work,root):
    require(all(d["num_threads"]==1 for d in threadpool_info()),"threads")
    x,y,g,_ = panel(root,False)
    source = signals(work,x)
    ids = np.arange(g.max()+1)
    rows = [np.flatnonzero(g==i) for i in ids]
    first = np.array([a[0] for a in rows])
    first_only = np.zeros(len(y),bool)
    first_only[first] = True
    frozen_scores = json.loads((HERE/"talk_results.json").read_text())["groups"]["all"]["methods"]
    diagnostic = {}
    for k,(s,t) in source.items():
        z = s>=t
        require(score(z,y,g)==frozen_scores[k],"frozen actions")
        diagnostic[k] = dict(**ranking(y,s),
                             first=rates(y[first_only],z[first_only])["balanced"],
                             later=rates(y[~first_only],z[~first_only])["balanced"])
    rng = np.random.default_rng(SEED)
    orders = [rng.permutation(ids) for _ in range(128)]
    results,all_ba = {},{}
    for key,(gram,prior) in matrices(x,source).items():
        runs = [sequence(y,g,rows,gram,prior,o) for o in orders]
        summary = summarize(runs)
        results[key] = summary
        all_ba[key] = np.array([r["metrics"][2] for r in runs])
        print(key,summary["balanced"]["mean"],summary["prefix_flips"],summary["withdraw_flips"],
              file=sys.stderr,flush=True)
    delta = all_ba["spectral_unit"]-all_ba["unit"]
    prior = frozen_scores[ANCHORS["spectral"]][2]
    # Feature row collisions. Store only aggregate group counts.
    patterns = {}
    for i,label in enumerate(y):
        row = tuple(x.indices[x.indptr[i]:x.indptr[i+1]])
        patterns.setdefault(row,set()).add(int(label))
    out = dict(code={f:sha256((HERE/f).read_bytes()).hexdigest() for f in LOCKS},
               rankings=diagnostic,feedback=results,seed=SEED,orders=len(orders),
               change_from_frozen=spread(all_ba["spectral_unit"]-prior),prior_effect=spread(delta),
               prior_better=int(np.sum(delta>0)),prior_worse=int(np.sum(delta<0)),
               first_positions=len(first),first_calls=int(y[first].sum()),
               later_positions=len(y)-len(first),later_calls=int(y[~first_only].sum()),
               call_first=score(first_only,y,g),always=score(np.ones(len(y),bool),y,g),
               distinct_patterns=len(patterns),conflicts=sum(len(u)>1 for u in patterns.values()))
    print(json.dumps(out,sort_keys=True,indent=2))


if __name__=="__main__":
    main(*(Path(p) for p in sys.argv[1:]))
