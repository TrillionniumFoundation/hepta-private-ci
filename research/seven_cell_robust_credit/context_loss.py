"""Exact decompositions on the completed X transfer. No new fitting."""
from collections import Counter,defaultdict
import json
from pathlib import Path
import sys
from context_score import grade,recover
from sense_prepare import HERE,check,digest,dump,pin


def limits(groups,labels,inputs):
    # A hindsight bound over any classifier using exactly the partition key.
    blocks = defaultdict(Counter)
    lengths = {}
    for g,y,(v,_) in zip(groups,labels,inputs,strict=True):
        blocks[g][y] += 1
        lengths[g] = max(lengths.get(g,0),sum(x>=0 for x in v))
    top = Counter()
    for key,freq in blocks.items():
        n = sum(freq.values())
        # Unobserved positions may not improve F1. Enumerate all bits up to the maximum width.
        scores = [sum(count*grade(action,gold)[0] for gold,count in freq.items())
                  for action in range(1<<lengths[key])]
        top.update(scores=max(scores),exact=max(freq.values()),support=max(freq[0],n-freq[0]),
                   incompatible=int(len(freq)>1),mixed=int(0<freq[0]<n))
    return dict(top,blocks=len(blocks))


def report(root,packet,file):
    ids,groups,inputs,labels,actions = recover(root,packet,file)
    k = len(labels)
    old = json.loads((HERE/"context_score.json").read_bytes())["transfer"]
    check(old["reference"]==pin(dump(labels)) and old["aligned"]==pin(dump(actions)),"confirmed tasks")
    methods = {}
    for name in ("local","initial","nearest","top","count"):
        stats = Counter()
        for g,item in zip(labels,actions,strict=True):
            y = item[name][0]
            score,hit,*_ = grade(y,g)
            reason = ("match" if hit else "unneeded" if g==0 else "silent" if y==0
                      else "disjoint" if not (g&y) else "partial")
            stats[reason] += 1
            stats[reason+"_loss"] += 10000-score
            # A correction of the binary gate preserves the nonempty answer, falling back to first rank.
            reroute = 0 if g==0 else (y or 1)
            # Correct membership with a frozen gate can only fix errors among nonempty pairs.
            improved = g if g and y else y
            stats["correct_gate_only"] += grade(reroute,g)[0]
            stats["correct_set_only"] += grade(improved,g)[0]
            stats["points"] += score
        reference = old["all"]["scores"][name]
        check(stats["points"]*16==reference["f1_16"] and stats["match"]*16==reference["hits_16"],"prior score")
        check(sum(v for k1,v in stats.items() if k1.endswith("_loss"))+stats["points"]==10000*k,"identity")
        check(stats["correct_set_only"]==10000*(k-stats["unneeded"]-stats["silent"]),"gate errors")
        methods[name] = dict(stats)
    widths = [sum(x>=0 for x in v) for v,_ in inputs]
    check(min(widths)>=1 and all(y<1<<n for y,n in zip(labels,widths,strict=True)),"available ranks")
    prefix = Counter()
    for n,y in zip(widths,labels,strict=True):
        choices = [grade((1<<r)-1,y) for r in range(n+1)]
        prefix.update(points=max(z[0] for z in choices),exact=max(z[1] for z in choices))
    ceiling = {k1:limits(keys,labels,inputs) for k1,keys in [
        ("count",widths),("votes",[tuple(v) for v,_ in inputs]),("votes_and_neighbor",list(map(
               lambda r:(tuple(r[0]),r[1]),inputs)))]}
    return dict(code=digest(HERE/"context_loss.py"),prior=digest(HERE/"context_score.json"),n=k,
           policy=methods,bounds=ceiling,best_prefix=prefix)


if __name__=="__main__":
    print(json.dumps(report(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
