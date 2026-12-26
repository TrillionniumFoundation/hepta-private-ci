"""Paired timings and exact comparison on every observed score interval of the frozen study."""
from collections import Counter
from hashlib import sha256
import os

from ...causal.tree import expand
from ...dominance.bounds import bounds,interval
from ...dominance.replay import models
from ...dominance.score import evaluations
from ...reproduce import read,require
from ...shared.train import parse,save
from ..forest import HERE,collect
from ..inverse.native import timed
from ..scan import KEYS,compare,best,restore
from .pool import Pool


def inputs(a,assets):
    ctx,_,own,_,model,_,_,_,worlds = assets
    forest,roots,events = collect(a,assets)
    require(forest==read(HERE,"forest.json"),"event identity")
    def score(i,tree):
        return i,evaluations(ctx,worlds[i],own,model,{0:tree})[0]
    batches = {0:[score(i,t) for i,t in enumerate(roots)]}
    for k in sorted(events):
        batches[k] = [score(i,t) for i,t in events[k]]
    return batches


def full(batches,summary):
    data,boxes = {},{}
    for k,updates in batches.items():
        data.update(updates)
        boxes[k] = bounds(list(data.values()),summary)
    return boxes,{}


def incremental(batches,summary):
    support = {v for updates in batches.values() for i,row in updates for v in row["payoff"]}
    pool = Pool(support)
    boxes = {}
    for k,updates in batches.items():
        for i,row in updates:
            pool.update(i,row)
        boxes[k] = pool.metrics()
    return boxes,dict(points=len(support),scale=str(pool.scale),
                      cells_updated=pool.upper.ops+pool.lower.ops)


def select(boxes):
    digest = sha256()
    eligible = {}
    counts = Counter()
    for k,box in boxes.items():
        if k:
            checks = compare(boxes[0],box)
            if all(checks.values()):
                eligible[k] = box
            counts.update(checks)
            digest.update(str((k,[box[key] for key in KEYS])).encode("ascii"))
    return dict(controls=dict(parent=0,free=best(list(boxes.items())),
                              primary=best(list(eligible.items())) if eligible else 0),
                eligible=len(eligible),stats=counts,segments=len(boxes),score_trace=digest.hexdigest(),
                eligible_words=list(eligible))


def apply(a,assets,controls):
    ctx,_,_,_,_,_,_,_,worlds = assets
    output = {}
    for tag,k in controls.items():
        actor,rec = restore(a,assets,k)
        trees = [expand(ctx,actor,p)[0] for p in worlds]
        output[tag] = dict(archive=rec,trace=sha256(ctx.canonical(trees).encode()).hexdigest())
    return output


def evaluate(a,assets,reverse):
    summary = assets[7].w.summary
    old = read(HERE,"training.json")
    batches,cost = timed(lambda:inputs(a,assets))
    answers,clocks,notes = {},{},{}
    strategies = [full,incremental]
    for strategy in reversed(strategies) if reverse else strategies:
        key = strategy.__name__
        (scores,profile),prep = timed(lambda:strategy(batches,summary))
        chosen,opt = timed(lambda:select(scores))
        deployed,actual = timed(lambda:apply(a,assets,chosen["controls"]))
        require(all(chosen[k]==old[k] for k in chosen if k!="eligible_words"),"training selection")
        for name,k in chosen["controls"].items():
            prior = old["archive"][str(k)]
            require(all(v==prior[z] for z,v in deployed[name].items()),"saved model")
            require(interval(scores[k],summary)==prior["raw"],"interval")
        answers[key] = scores,chosen,deployed
        notes[key] = profile
        bill = dict(inputs=cost,pool=prep,select=opt,write_and_check=actual)
        clocks[key] = dict(bill,total={c:sum(row[c] for row in bill.values()) for c in cost})
        print(key,clocks[key],flush=True)
    require(answers["full"]==answers["incremental"],"not identical on every interval")
    _,selection,saved = answers["full"]
    result = dict(selection=selection,updated_rows=sum(map(len,batches.values())),
                  checked_endpoints=2*len(KEYS)*len(batches),profile=notes,artifacts=saved,
                  earlier=sha256((HERE/"training.json").read_bytes()).hexdigest(),
                  fresh_worlds=0,bp_comparison=False)
    x,y = clocks["full"],clocks["incremental"]
    checks = dict(pool=4*y["pool"]["cpu_ns"]<x["pool"]["cpu_ns"],
                  cpu=y["total"]["cpu_ns"]<x["total"]["cpu_ns"],
                  wall=y["total"]["wall_ns"]<x["total"]["wall_ns"])
    return result,dict(methods=clocks,reverse=reverse,checks=checks)


if __name__=="__main__":
    a = parse()
    def trial():
        with models(a) as (assets,_):
            return evaluate(a,assets,os.environ["ORDER"]=="reverse")
    (result,clocks),both = timed(trial)
    save(a.out,"results.json",result)
    save(a.out,"times.json",dict(clocks,combined=both))
