"""Forecast from observed seed pairs only. No evaluator or archive access."""
from dataclasses import dataclass

import numpy as np

from .numeric import categorical, decode, greedy, independent, recurrent
from .source import ACTIONS, END, INDEX, WORDS, check


GROUPS = (1,2,4,8,16,32,64)
SEEDS = tuple(range(2412600,2412632))
COLUMNS = np.arange(64)


def aggregate(counts,ids):
    unique = int(ids.max())+1
    out = np.zeros((unique,counts.shape[1]),dtype=np.int64)
    np.add.at(out,ids,counts)
    check(np.array_equal(np.unique(ids),np.arange(unique)),"empty groups")
    return out


def smooth(counts):
    prior = counts.sum(axis=0)+1
    prior = prior/prior.sum()
    return (counts+4*prior)/(counts.sum(axis=1,keepdims=True)+4)


def transitions(inputs,targets):
    out = np.zeros((64,ACTIONS),dtype=np.int64)
    for ctx,word in zip(inputs,targets,strict=True):
        for label in word:
            out[ctx,label] += 1
            if label==END:
                break
            ctx = 8*(ctx%8)+label
    return out


def hierarchy(counts):
    # Weighted Ward on the original smoothed context distributions. Refit
    # smoothed categorical probabilities from pooled raw counts afterwards.
    ids = COLUMNS.copy()
    mass = counts.sum(axis=1)+4
    sums = smooth(counts)*mass[:,None]
    result = {64:ids.copy()}
    for n in range(64,1,-1):
        a,b = np.triu_indices(n,1)
        difference = sums[a]/mass[a,None]-sums[b]/mass[b,None]
        cost = (difference*difference).sum(axis=1)*(mass[a]*mass[b])/(mass[a]+mass[b])
        idx = int(cost.argmin())
        u,v = a[idx],b[idx]
        ids[ids==v] = u
        ids[ids>v] -= 1
        sums[u] += sums[v]
        mass[u] += mass[v]
        sums = np.delete(sums,v,axis=0)
        mass = np.delete(mass,v)
        if n-1 in GROUPS:
            result[n-1] = ids.copy()
    return result


def estimate(x,y,n,groups,classes,native):
    check(x.shape==y.shape==(n,) and ((x>=0)&(x<64)).all()
          and ((y>=0)&(y<classes)).all(),"target or input")
    rows = np.zeros((64,classes),dtype=np.int64)
    np.add.at(rows,(x,y),1)
    return native.score(smooth(aggregate(rows,groups)))[groups]


def only_terminal(x,y3,groups,native):
    # The full trial does not enter this call.
    return categorical(estimate(x,y3,len(x),groups,ACTIONS,native))


def controls():
    copy = np.zeros((64,len(WORDS)),dtype=np.int64)
    alternate = np.zeros_like(copy)
    for i in COLUMNS:
        copy[i,INDEX[(i%8,)*3]] = 1
        next_step = int(i%8==0)
        alternate[i,INDEX[(next_step,1-next_step,next_step)]] = 1
    return dict(copy=decode(copy),alternate=decode(alternate),uniform=decode(np.ones_like(copy)))


@dataclass(frozen=True)
class Models:
    policies: dict
    random: tuple
    greedy: np.ndarray
    audit: dict


def learn(train,native):
    x,y = train.seeds,train.labels
    counts = transitions(x,y)
    cuts = hierarchy(counts)
    last = COLUMNS%8
    models = controls()
    groups = {f"ward{n}":cuts[n] for n in GROUPS}
    groups["last"] = last
    for name,ids in groups.items():
        proposal = smooth(aggregate(counts,ids))
        logits = native.score(proposal)
        table = logits[ids]
        models[name] = recurrent(table)
        if name=="ward8":
            separate = np.vstack([native.score(row[None,:]) for row in proposal])
            check(np.array_equal(logits,separate),"bank disagreement")
            models["bank"] = recurrent(separate[ids])
            models["reverse"] = models[name].permute(8*(COLUMNS%8)+COLUMNS//8)
            greedy_paths = greedy(table)
    random = []
    for seed in SEEDS:
        assignment = np.random.default_rng(seed).permutation(np.repeat(COLUMNS[:8],8))
        logits = native.score(smooth(aggregate(counts,assignment)))[assignment]
        random.append(recurrent(logits))
    for name,ids in (("last",last),("pair",COLUMNS)):
        direct = estimate(x,train.paths,len(x),ids,len(WORDS),native)
        marginals = [estimate(x,y[:,t],len(x),ids,ACTIONS,native) for t in range(3)]
        models["direct_"+name] = decode(direct)
        models["independent_"+name] = independent(marginals)
        models["terminal_"+name] = only_terminal(x,y[:,2].copy(),ids,native)
    return Models(models,tuple(random),greedy_paths,
                  dict(transitions=int(counts.sum()),seen_contexts=int((counts.sum(axis=1)>0).sum()),
                       groups=cuts[8].tolist(),sizes=np.bincount(cuts[8]).tolist(),
                       cluster_rows=aggregate(counts,cuts[8]).sum(axis=1).tolist(),
                       changed_path_on_reversal=int((models["ward8"].best!=models["reverse"].best).sum())))
