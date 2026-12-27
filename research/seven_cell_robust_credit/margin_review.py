"""Development diagnostics across geography, time, and nested decision rules."""
import json
import sys
from pathlib import Path

import numpy as np

from fremont_reference import recorded
from margin_cpu import OPTIONS
from scale_audit import check
from settle_split_check import digest

ZERO = OPTIONS.index((0,)*6)


def ledger(file):
    ref = recorded("margin_cpu.json")
    keys = recorded("margin_pack.json")["rows"]
    check(digest(file.read_bytes())==ref["summary"] and len(OPTIONS)==ref["configs"])
    results = np.memmap(file,mode="r",dtype="<i4").reshape(len(OPTIONS),len(keys),3)
    check(np.count_nonzero(results[ZERO])==0)
    return keys,results


def choose(scores,valid=None):
    if valid is None:
        valid = np.ones(len(OPTIONS),bool)
    keep = valid & (scores[:,0]>0) & (scores[:,1]>=0)
    if not keep.any():
        return ZERO
    ids = np.where(keep)[0]
    loss,hit,moved = scores[ids].T
    return int(ids[np.lexsort((ids,moved,-hit,-loss))[0]])


def diagnostic(keys,results):
    blocks = np.array([(int(k[-4:])-2016)//2 for c,k,*rest in keys])
    places = np.array([row[0] for row in keys])
    panel = np.stack([np.stack([results[:,(places==c)&(blocks==i)].sum(1)
                               for i in range(5)],axis=1) for c in (0,1)],axis=1)
    all_scores = panel.sum(2)
    good = (panel[:,:,:,0]>0)&(panel[:,:,:,1]>=0)
    totals = (all_scores[:,:,0]>0)&(all_scores[:,:,1]>=0)
    def report(i):
        gain = results[i,:,0]
        return dict(weights=OPTIONS[i],index=i,by_period=panel[i].tolist(),overall=all_scores[i].tolist(),
                    wins=[int(np.sum(gain[places==k]>0)) for k in (0,1)],
                    losses=[int(np.sum(gain[places==k]<0)) for k in (0,1)])
    selected = {}
    degree = np.count_nonzero(np.asarray(OPTIONS),axis=1)
    for city,name in enumerate(["west","east"]):
        selected[name+"_full"] = report(choose(all_scores[:,city]))
        selected[name+"_early"] = report(choose(panel[:,city,:2].sum(1)))
    for k in (1,2,6):
        early = panel[:,:,:2].sum(2)
        enough = (early[:,:,0]>0)&(early[:,:,1]>=0)
        rule = choose(early.sum(1),enough.all(1)&(degree<=k))
        selected[f"initial{k}"] = report(rule)
    for v,title in [(totals.all(1),"both"),(good.all((1,2)),"every")]:
        selected[title] = report(choose(all_scores.sum(1),v))
    viable = np.stack([np.bincount(degree[v],minlength=7) for v in
                      (totals[:,0],totals[:,1],totals.all(1),good.all((1,2)))])
    # At block j use only the total gain and hit count on released blocks.
    history = []
    for j in range(1,5):
        train = panel[:,:,:j].sum(2)
        admissible = ((train[:,:,0]>0)&(train[:,:,1]>=0)).all(1)
        rule = choose(train.sum(1),admissible)
        history.append(dict(period=j,rule=rule,weights=OPTIONS[rule],
                            training=train[rule].tolist(),future=panel[rule,:,j].tolist()))
    oracle = {}
    for c in (0,1):
        oracle[c] = dict(wins=int(max(np.count_nonzero(results[:,places==c,0]>0,axis=1))),
                         blocks=int(np.max(good[:,c].sum(1))))
    return dict(coverage=viable.tolist(),maximum=oracle,rules=selected,rolling=history)


if __name__=="__main__":
    print(json.dumps(diagnostic(*ledger(Path(sys.argv[1]))),sort_keys=True,indent=2))
