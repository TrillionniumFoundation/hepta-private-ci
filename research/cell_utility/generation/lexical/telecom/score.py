"""Aggregate across complete paired tasks only after reproducing the training lock."""
import json
from pathlib import Path
import sys
from time import process_time_ns as clock

import numpy as np

from ...data import require
from .. import language,student
from ..fit import emit
from ..score import average,LOG2
from . import corpus,weights
from .fit import HERE,prepare,ridge_scores,outputs

PAIRS = (("text","scalar","half"),("text","adaptive","half"),
         ("text","adaptive","scalar"),("text","adaptive","neural"),
         ("text","adaptive","kn90_half"),("text","adaptive","kn90"),
         ("action","adaptive","neural"),("action","adaptive","ridge"))


def paired(diagnostic,exposure,gains):
    """Within task and teacher: larger versus smaller counts, never a predictor."""
    groups = []
    for task in np.unique(diagnostic[:,0]):
        ids = np.flatnonzero(diagnostic[:,0]==task)
        require(len(ids)==4,"paired trials")
        order = ids[np.lexsort((diagnostic[ids,1],diagnostic[ids,exposure]))]
        low,high = order[:2],order[2:]
        if diagnostic[low,exposure].mean()==diagnostic[high,exposure].mean():
            continue
        def half(t):
            z = gains[t].sum(axis=0)
            return dict(exposure=float(diagnostic[t,exposure].mean()),
                        language=float(z[0]/z[1]),action=float(z[2]/z[3]))
        l,h = half(low),half(high)
        groups.append(dict(low=l,high=h,high_minus_low={k:h[k]-l[k] for k in l}))
    return dict(tasks=len(groups),means=average(groups) if groups else {})


def mixed_mass(mass,alpha):
    """Convert the same visible first-block distribution into the mixed student."""
    p = np.broadcast_to(np.asarray(alpha),(len(mass),))
    out = mass*p[:,None]
    out[:,-1] += 1.-p
    require(np.allclose(out.sum(1),1.,atol=1.e-10,rtol=0.),"opening mass")
    return out


def language_metrics(text,logp,masks):
    loss = -logp/LOG2
    require(np.isfinite(loss).all() and (loss>=-1.e-9).all(),"valid language scores")
    group = text.tasks[text.message]
    n = np.bincount(text.tasks,weights=text.size)
    rates = np.bincount(group,weights=loss)/n
    def terms(ix):
        symbols = int(text.length[ix].sum())
        return dict(blocks=int(ix.sum()),symbols=symbols,
                    bits=float(loss[ix].sum()/symbols) if symbols else None)
    return dict(macro=float(rates.mean()),micro=float(loss.sum()/n.sum()),
                slices={k:terms(mask) for k,mask in masks.items()}),rates


def action_metrics(rows,data,diagnostic,choices,openings=None):
    idx = data.actions.numpy()
    hit = choices==data.labels.numpy()
    group = np.array([rows[i].task for i in idx])
    trial = np.array([rows[i].trial for i in idx])
    first = np.array([rows[i].first for i in idx],bool)
    call = np.array([bool(rows[i].action) for i in idx],bool)
    role = data.x.numpy()[idx,0].astype(bool)
    rates = np.bincount(group,weights=hit)/np.bincount(group)
    good = (np.bincount(trial,weights=1-hit)==0)&(diagnostic[:,4]==0)
    complete = np.bincount(diagnostic[:,0],weights=good)==4
    m = dict(macro=float(rates.mean()),hits=int(hit.sum()),tool_hits=int(hit[call].sum()),
             after_user_hits=int(hit[~role].sum()),after_tool_hits=int(hit[role].sum()),
             first_hits=int(hit[first].sum()),all_actions=int(good.sum()),
             all_four=int(complete.sum()))
    if openings is not None:
        joint = hit & (call|openings[idx])
        all_joint = (np.bincount(trial,weights=1-joint)==0)&(diagnostic[:,4]==0)
        m.update(opening_hits=int(openings.sum()),first_joint=int(joint[first].sum()),
                 all_joint=int(all_joint.sum()))
    return m,rates,hit


def masks_for(text,training):
    n = np.fromiter((training.frequency[w] for w in text.parts),np.int64)
    return dict(absent=n==0,rare=(n>0)&(n<=5),frequent=n>5,
                terminal=text.offset==text.n[text.message]-1,opening=text.offset==0)


def measure(rows,diagnostic,data,text,kn,ridge,model,coef,frozen,kernel,masks):
    t = clock()
    base = kn["kn90_half"]
    net,g,neural,mass = outputs(model,data,text,base)
    timing = dict(network_ns=clock()-t)
    t = clock()
    state = data.x.numpy()
    lexical = weights.lexical_groups(text,state,g)
    role = state[data.actions.numpy(),0].astype(int)
    alpha = dict(half=.5,scalar=coef["text"],adaptive=np.array(coef["text_groups"])[lexical])
    beta = dict(half=.5,scalar=coef["action"],adaptive=np.array(coef["action_groups"])[role])
    # The target enters only the probability lookup, never the group selection.
    logs = dict(kn,neural=net)
    probs = dict(neural=neural,ridge=ridge)
    for name in alpha:
        logs[name] = weights.blend_logp(base,net,alpha[name])
        probs[name] = ridge+np.broadcast_to(beta[name],(len(ridge),))[:,None]*(neural-ridge)
    timing["mix_ns"] = clock()-t
    t = clock()
    openings = {}
    for name,fraction in (("neural",1.),("half",.5),("scalar",coef["text"]),
                          ("adaptive",coef["text_groups"][0])):
        out = np.zeros(len(rows),bool)
        first = mixed_mass(mass,fraction)
        for i,index in enumerate(np.flatnonzero(text.offset==0)):
            guess = language.opening(frozen.source.vocab,first[i],kernel)
            out[text.events[i]] = guess==text.parts[index]
        openings[name] = out
    timing["greedy_ns"] = clock()-t
    metrics,rates,hits = dict(text={},action={}),dict(text={},action={}),{}
    for k,logp in logs.items():
        metrics["text"][k],rates["text"][k] = language_metrics(text,logp,masks)
    choices = {k:p.argmax(1) for k,p in probs.items()}
    choices["reply"] = np.zeros(len(ridge),np.int64)
    for name,choice in choices.items():
        metrics["action"][name],rates["action"][name],hits[name] = action_metrics(
            rows,data,diagnostic,choice,openings.get(name))
    act_trial = np.fromiter((rows[i].trial for i in data.actions.numpy()),np.int64)
    reply_trial = np.fromiter((rows[i].trial for i in text.events),np.int64)
    gains = np.column_stack((
        np.bincount(reply_trial[text.message],weights=(logs["adaptive"]-logs["half"])/LOG2,
                    minlength=len(diagnostic)),
        np.bincount(reply_trial,weights=text.size,minlength=len(diagnostic)),
        np.bincount(act_trial,weights=hits["adaptive"].astype(int)-hits["half"]),
        np.bincount(act_trial)))
    require(np.all(gains[:,1]>0) and np.all(gains[:,3]>0),"episode coverage")
    metrics["pairs"] = dict(private=paired(diagnostic,2,gains),pace=paired(diagnostic,3,gains))
    return metrics,rates,timing


def panel(repo,frozen,teacher):
    start = clock()
    items,summary,_ = corpus.stage(repo,"held",frozen.roster,held=teacher)
    rows,diagnostics = corpus.encode(items,summary,frozen.mapping)
    del items
    text = language.Text(rows)
    data = student.encode(rows,text,frozen.catalog,frozen.source.vocab)
    meta = summary[teacher]
    require(meta["tasks"]==38 and meta["trials"]==152 and (data.tag==0).all(),
            "held population")
    meta.update(blocks=len(text.parts),unknown=int((data.labels<0).sum()),
                first_calls=sum(r.first and bool(r.action) for r in rows))
    costs = dict(input_ns=clock()-start)
    start = clock()
    kn = {k:v for k,v in language.rates(frozen.kn,text,True) if k.startswith("kn90")}
    kernel = language.kernel(frozen.kn)
    masks = masks_for(text,frozen.source)
    ridge = ridge_scores(data,frozen.ridge)
    costs["baseline_ns"] = clock()-start
    result = [measure(rows,diagnostics,data,text,kn,ridge,model,coef,frozen,kernel,masks)
              for model,coef in zip(frozen.nets,frozen.coefficients,strict=True)]
    metrics,rates,seed_costs = zip(*result,strict=True)
    costs["runs"] = seed_costs
    averaged = {kind:{k:np.mean([r[kind][k] for r in rates],axis=0)
                      for k in rates[0][kind]} for kind in rates[0]}
    require(all(l["slices"][k]["blocks"]>0 for m in metrics for l in m["text"].values()
                for k in l["slices"]),"empty lexical stratum")
    return dict(sample=meta,metrics=average(metrics),
                seeds=[{kind:{k:v["macro"] for k,v in m[kind].items()}
                        for kind in ("text","action")} for m in metrics]),averaged,costs


def comparisons(rates):
    order = [(source,*row) for source in ("o4","mini") for row in PAIRS]
    columns = [(1 if k=="action" else -1)*(rates[s][k][a]-rates[s][k][b])
               for s,k,a,b in order]
    changes = np.column_stack(columns)
    require(changes.shape==(38,16),"paired testing family")
    rng = np.random.default_rng(24122960)
    boot = np.empty((20000,16))
    for start in range(0,len(boot),200):
        boot[start:start+200] = changes[rng.integers(38,size=(200,38))].mean(1)
    lo,hi = np.quantile(boot,[.025/16,1-.025/16],axis=0)
    items = []
    for j,(source,k,a,b) in enumerate(order):
        d = changes[:,j]
        items.append(dict(source=source,metric=k,method=a,baseline=b,
                          improvement=float(d.mean()),interval=[float(lo[j]),float(hi[j])],
                          wins=int((d>0).sum()),ties=int((d==0).sum()),losses=int((d<0).sum()),
                          passed=bool(lo[j]>0)))
    def passed(kind,model,baseline):
        matches = [z for z in items if (z["metric"],z["method"],z["baseline"])==
                   (kind,model,baseline)]
        require(len(matches)==2,"paired teacher result")
        return all(z["passed"] for z in matches)
    half = passed("text","adaptive","half")
    verdict = dict(scalar=passed("text","scalar","half"),adaptive=half,
                   grouped=half and passed("text","adaptive","scalar"),
                   action=all(passed("action","adaptive",b) for b in ("neural","ridge")))
    return items,verdict


def study(repo):
    lock,timing,frozen = prepare(repo)
    require(lock==json.loads((HERE/"lock.json").read_text()),"frozen fit and calibration")
    results,rates = {},{}
    for name in ("o4","mini"):
        results[name],rates[name],timing[name] = panel(repo,frozen,name)
    tests,passed = comparisons(rates)
    return dict(panels=results,tests=tests,passed=passed),timing


if __name__=="__main__":
    student.configure()
    results,timing = study(Path(sys.argv[1]))
    print(json.dumps(timing,sort_keys=True),file=sys.stderr)
    emit(results)
