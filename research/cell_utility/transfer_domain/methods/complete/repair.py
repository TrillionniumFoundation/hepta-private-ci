"""Predict improvements over the visible original. No teacher features or actions."""
import json
from pathlib import Path
import sys
from time import process_time_ns
import numpy as np

from .expand import HERE,collect,prepare,unique_winner,nets,paired,report,require
from .screen import scores,assess


def context(x,steps,base):
    anchors = np.full(steps.max()+1,-1)
    require(np.bincount(steps,weights=base).max()<=1,"multiple originals")
    anchors[steps[base]] = np.flatnonzero(base)
    source = anchors[steps]
    has = source>=0
    prior = x[np.maximum(source,0)]*has[:,None]
    return np.c_[x,prior,x-prior,has],source


def train(x,steps,base,y,t):
    import sklearn
    from sklearn.ensemble import HistGradientBoostingClassifier,HistGradientBoostingRegressor
    require(sklearn.__version__=="1.8.0","implementation drift")
    z,source = context(x,steps,base)
    config = dict(max_iter=100,max_leaf_nodes=15,learning_rate=.08,l2_regularization=1.,
                  min_samples_leaf=20,early_stopping=False,random_state=24122699)
    weights = 1/np.bincount(steps)[steps]
    a = process_time_ns()
    model = HistGradientBoostingClassifier(**config).fit(x[t],y[t,0],sample_weight=weights[t])
    b = process_time_ns()
    selected = t&~base
    refs = source[selected]
    require(np.all(t[np.maximum(0,refs)]|(refs<0)),"label split")
    ref_label = np.zeros(len(refs))
    ref_label[refs>=0] = y[refs[refs>=0],0]
    target = y[selected,0].astype(float)-ref_label
    group = steps[selected]
    w = 1/np.bincount(group)[group]
    correction = HistGradientBoostingRegressor(**config).fit(z[selected],target,sample_weight=w)
    c = process_time_ns()
    return model.predict_proba(x)[:,1],correction.predict(z),dict(exact=b-a,change=c-b)


def replace(p,gain,steps,base,guarded):
    require(np.all(np.isfinite(p)) and np.all(np.isfinite(gain)),"nonfinite")
    alt = ~base
    keep = np.zeros(len(steps),bool)
    if not alt.any():
        return base.copy()
    keep[alt] = unique_winner(p[alt],steps[alt])
    old = np.full(steps.max()+1,-1.)
    old[steps[base]] = p[base]
    ref = old[steps]
    keep &= (p>ref)&((ref<0)|(gain>0)|np.full(len(base),not guarded))
    touched = np.bincount(steps,weights=keep)>0
    winner = keep|(base&~touched[steps])
    require(np.bincount(steps,weights=winner).max()<=1,"multiple winners")
    return winner


def changes(new,old,y,steps,g,h):
    def tally(t,correct):
        return np.bincount(steps,weights=t&(y[:,0]==correct))>0
    ok,bad = tally(new,True),tally(new,False)
    prior,err = tally(old,True),tally(old,False)
    require(not ((new|old)&~h[g]).any(),"invalid scope")
    return dict(rescued=int((ok&~prior).sum()),lost=int((~ok&prior).sum()),
        extra_errors=int((bad&~err).sum()),avoided_errors=int((~bad&err).sum()),
        both_accepted=int(((ok|bad)&(prior|err)).sum()),unchanged=int((new&old).sum()))


def study(x,y,g,n,fold,steps,base):
    t,h = (fold=="train")[g],fold=="assess"
    prior = json.loads((HERE/"screen.json").read_bytes())["policies"]["products"]
    s = np.zeros(len(x))
    s[base],_ = scores(x[base,:55],y[base],t[base],True)
    old,check = report(s,base,y,g,n,fold)
    require(prior["assessment"]==check["assessment"],"screen")
    baseline = nets(old,y,g,h)
    p,delta,cpu = train(x,steps,base,y,t)
    reports = {}
    for k,winner in (("restrict",base),("open",replace(p,delta,steps,base,False)),
                     ("signed",replace(p,delta,steps,base,True)),("preserve",None)):
        if k=="preserve":
            # Proposal-level winner overlay, never a second selection for a step.
            original = (np.bincount(steps,weights=old)>0)[steps]
            take = old|(selected&~original)
            winner = old|(retained&~original)
            r = dict(assessment=assess(take[winner],y[winner],g[winner],n,h))
        else:
            take,r = report(p,winner,y,g,n,fold)
            if k=="signed":
                selected,retained = take,winner
        report_net = paired(nets(take,y,g,h),baseline)
        c = changes(take,old,y,steps,g,h)
        change = c["rescued"]-c["lost"]-4*(c["extra_errors"]-c["avoided_errors"])
        require(change==report_net["net_change"]==r["assessment"]["net"]-int(baseline.sum()),"net")
        r.update(changes=c,paired=report_net,
                 candidate_changes=changes(winner&h[g],base&h[g],y,steps,g,h))
        reports[k] = r
    a = reports["signed"]
    return dict(policies=reports,screen=check,cpu_ns=cpu,
                passed=a["assessment"]["passed"] and a["paired"]["interval"][0]>0)


if __name__=="__main__":
    repo = Path(sys.argv[1])
    print(json.dumps(study(*collect(repo,prepare(repo))),indent=2,sort_keys=True,allow_nan=False))
