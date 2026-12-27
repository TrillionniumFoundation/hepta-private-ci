"""Task-ordered hard grouping. Teacher identity never enters the partition objective."""
from itertools import combinations
import json
from pathlib import Path
import sys

import numpy as np

from hia_online.check import require
from hia_online.study_pair import score
from prefix import root,task_root
from transfer_domain.score import read_target
from ..adaptive.compare import rows
from .online import ETA,metrics,play,soft
from .study import fit,variants

TYPES = ("o4","gpt","claude")
METHODS = ("self","uniform","linked","group","teacher","random")


def partitions(left):
    if not left:
        yield ()
        return
    for peers in combinations(left[1:],3):
        remain = tuple(i for i in left[1:] if i not in peers)
        for tail in partitions(remain):
            yield ((left[0],*peers),*tail)


def matrix(groups):
    m = np.zeros((12,12),dtype=int)
    for g in groups:
        m[np.ix_(g,g)] = 1
    require((m.sum(axis=0)==4).all() and (m.diagonal()==1).all(),"partition")
    return m


def choose(weights):
    require(weights.shape==(12,12) and np.isfinite(weights).all(),"graph")
    pairs = weights+weights.T
    scores = {g:sum(pairs[i,j] for i,j in combinations(g,2))
              for g in combinations(range(12),4)}
    ranked = [(sum(scores[g] for g in groups),groups)
              for groups in partitions(tuple(range(12)))]
    ranked.sort(key=lambda x:(-x[0],x[1]))
    require(len(ranked)==5775,"balanced population")
    return ranked[0][1],ranked


def evaluate_membership(assignment,ranked,known):
    truth = matrix(known)
    graph = matrix(assignment)
    actual = next(i for i,v in enumerate(ranked) if np.array_equal(matrix(v[1]),truth))
    marks = np.array([s for s,_ in ranked])
    same = int((np.triu(graph*truth,k=1)).sum())
    # Both groupings have exactly 18 of the 66 possible pairs.
    ari = (same-18*18/66)/(18-18*18/66)
    return dict(score=float(marks[0]),runner_up_gap=float(marks[0]-marks[1]),
                tied_within_1e12=int((np.abs(marks-marks[0])<=1e-12).sum()),
                known_score=float(marks[actual]),rank=actual+1,partitions=len(marks),
                overlap_pairs=same,pair_agreement=(66-2*(18-same))/66,ari=ari,
                mixing=sorted([sorted((len(set(g)&set(h)) for h in known),reverse=True)
                               for g in assignment]))


def random_triples():
    return [np.asarray(list(combinations([j for j in range(12) if j!=i],3))) for i in range(12)]


def random_metric(pred,i,y,choices):
    prob = (pred[:,i,None]+pred[:,choices].sum(axis=2))/4
    good = np.where(y[:,None]==1,prob>.5+1e-12,prob<.5-1e-12)
    return float(((prob-y[:,None])**2).mean()),float(good.mean())


def stream3(folder,teacher,binary,maps,heads):
    eps,_ = read_target(folder,teacher)
    roster = sorted({task_root("telecom",e["task_id"]) for e in eps})
    require(len(roster)==114 and len(eps)==456,"roster")
    seq,y,_ = rows(eps,"telecom",teacher)
    views = variants(seq,maps,binary/"ties")
    labels = np.array(y)
    decisions = []
    for name,u in views.items():
        w = heads[name]
        score(binary/"replay",u,labels,w.T)
        decisions.append(np.sign(u@(w[:,1]-w[:,0])))
    calls = (np.asarray(decisions).T+1)/2
    panels = {}
    offset = 0
    for ep in eps:
        count = len(rows([ep],"telecom",teacher)[1])
        key = task_root("telecom",ep["task_id"]),ep["trial"]
        require(key not in panels,"repeated trial")
        panels[key] = calls[offset:offset+count],labels[offset:offset+count]
        offset += count
    require(offset==len(y),"unaligned")
    return roster,[[panels[k,i] for i in range(4)] for k in roster]


def execute(tasks,known):
    first,_,_ = play(tasks[:57],8)
    groups,ranked = choose(np.array(first["final"]))
    report = evaluate_membership(groups,ranked,known)
    selected,oracle = matrix(groups),matrix(known)
    triples = random_triples()
    local = np.zeros((12,12))
    links = np.zeros_like(local)
    stale = soft(local)
    logs = np.full((len(tasks)-57,12,len(METHODS),2),np.nan)
    epochs = [0,0]
    for t,batch in enumerate(tasks):
        current,p = soft(local),soft(links)
        if t==57:
            require(np.allclose(p,first["final"],rtol=0,atol=1e-13),"cutover")
        predictions = []
        for i,(x,y) in enumerate(batch):
            u = stale.copy()
            u[i] = current[i]
            predictions.append((x@u.T,x,y))
        for i,(a,x,y) in enumerate(predictions):
            if not len(y):
                continue
            if t>=57:
                pred = (a[:,i],a.mean(axis=1),a@p[i],a@selected[i]/4,a@oracle[i]/4)
                for j,v in enumerate(pred):
                    logs[t-57,i,j] = metrics(v,y)
                logs[t-57,i,-1] = random_metric(a,i,y,triples[i])
            local[i] += ((x-y[:,None])**2).mean(axis=0)
            links[i] += ((a-y[:,None])**2).mean(axis=0)
        if (t+1)%8==0 and t+1<len(tasks):
            stale = soft(local)
            epochs[int(t>=57)] += 1
    full = sum(epochs)*12*11*12*8
    hard = (epochs[0]*11+epochs[1]*3)*12*12*8
    report.update(epochs=epochs,full_bytes=full,group_bytes=hard,missing=int(np.isnan(logs[:,:,0,0]).sum()))
    return report,logs


def summarize(scores):
    output = {k:dict(zip(("brier","accuracy"),np.nanmean(scores[:,:,i],axis=(0,1)).tolist()))
              for i,k in enumerate(METHODS)}
    idx = np.random.default_rng(241226111).integers(0,len(scores),(4000,len(scores)))
    passed = output["group"]["accuracy"]>=output["self"]["accuracy"]
    for name in ("self","random","uniform","linked"):
        d = scores[:,:,3,0]-scores[:,:,METHODS.index(name),0]
        boot = np.nansum(d,axis=1)[idx].sum(axis=1)/np.isfinite(d).sum(axis=1)[idx].sum(axis=1)
        interval = np.quantile(boot,[.025,.975]).tolist()
        output["minus_"+name] = dict(mean=float(np.nanmean(d)),interval=interval)
        if name!="linked":
            passed = passed and interval[1]<0 and np.nanmean(d)<0
    output["passes"] = bool(passed)
    return output


def run(chain,toolchain,compiler,archive,folder,bin_dir):
    maps,heads,info = fit(chain,toolchain,compiler,archive,bin_dir)
    data = [stream3(folder,t,bin_dir,maps,heads) for t in TYPES]
    require(all(a==data[0][0] for a,_ in data),"different tasks")
    order = sorted(range(12),key=lambda k:root(["order-12-v1",k]))
    known = [tuple(i for i,k in enumerate(order) if k//4==t) for t in range(3)]
    tasks = [[data[j//4][1][i][j%4] for j in order] for i in range(114)]
    report,scores = execute(tasks,known)
    result = {t:summarize(scores[:,indices]) for t,indices in zip(TYPES,known)}
    return dict(solver=info,partition=report,panels=result,passes=all(x["passes"] for x in result.values()),
                n=sum(len(y) for task in tasks for x,y in task))


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
