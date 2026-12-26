"""Verify every payoff and decision count for frozen E6 parameters by two independent traversals."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
import os
from pathlib import Path

from ...dominance.bounds import bounds,interval
from ...dominance.replay import models
from ...dominance.score import evaluations
from ...shared.train import parse,save
from ...reproduce import read,require
from ..forest import collect,HERE
from ..inverse.native import timed
from ..scan import restore
from .reader import reader,HEAD
from .distribution import forward,suffix,stream


def history(ctx,worlds,law,model,starts,events):
    oracles = [ctx.Oracle(w,law,model["confusion"]) for w in worlds]
    def dist(i,t):
        return suffix(ctx,worlds[i],oracles[i],t)
    records = [[(0,dist(i,t))] for i,t in enumerate(starts)]
    for k in sorted(events):
        for i,t in events[k]:
            records[i].append((k,dist(i,t)))
    return records


def expectation(distribution):
    marginal = Counter()
    calls = F()
    for (r,n),p in distribution.items():
        marginal[r] += p
        calls += n*p
    return dict(marginal),calls


def actual(ctx,worlds,actor,law,model,reference,previous,trees,summary,anchor):
    masses,labels,rows = [],[],[]
    digest = sha256()
    counts = Counter()
    for i,p in enumerate(worlds):
        oracle = ctx.Oracle(p,law,model["confusion"])
        result,seen,tree = forward(ctx,p,oracle,actor,None if previous is None else previous[i])
        require(tree==trees[i],"action tree")
        require(reference[i]==result,"full joint mismatch")
        baseline = evaluations(ctx,p,law,model,{0:tree})[0]
        require(expectation(result)==(baseline["payoff"],baseline["calls"]),"prior score")
        digest.update(str(sorted(result.items())).encode())
        counts.update(worlds=1,atoms=len(result),predictions=len(seen),
                      positive=sum(v[0]>0 for v in seen.values()))
        masses.append(seen)
        labels.append(tree)
        rows.append(baseline)
    trace = sha256(ctx.canonical(labels).encode()).hexdigest()
    intervals = interval(bounds(rows,summary),summary)
    if anchor:
        require(trace==anchor["trace"] and intervals==anchor["raw"],"original receipt")
    return masses,dict(counts=counts,trace=trace,joint=digest.hexdigest(),metrics=intervals,
                       original_metrics_checked=bool(anchor))


def decode(parser,segments,word):
    results,checks = [],[]
    for packet in segments:
        calls = Counter()
        parsed = parser.world_event_pmfs(iter(packet),word,calls)
        require(tuple(parsed)==parser.WORLDS,"world order")
        results.extend(parsed.values())
        checks.append(calls)
    return results,checks


def evaluate(a,assets,parser):
    ctx,_,own,_,model,more,_,impl,worlds = assets
    training = read(HERE,"training.json")
    (forest,roots,events),capture_time = timed(lambda:collect(a,assets))
    require(forest==read(HERE,"forest.json") and len(worlds)==256,"tree lock")
    top = forest["top"]
    controls = dict(training["controls"],boundary=top)
    words = sorted(set(controls.values()))
    require(words[0]==0 and words[-1]==top<parser.MAXIMUM,"bounded")
    actors,recipes,trees = {},{},{}
    work = roots.copy()
    position = 0
    changes = sorted(events)
    for k in words:
        while position<len(changes) and changes[position]<=k:
            for i,t in events[changes[position]]:
                work[i] = t
            position += 1
        actor,recipe = restore(a,assets,k)
        if str(k) in training["archive"]:
            require(training["archive"][str(k)]["archive"]==recipe,"archive identity")
        trees[k],actors[k],recipes[k] = work.copy(),actor,recipe
    require(position==len(changes),"all changes used")
    print("controls",controls,flush=True)
    result,clock = {},{}
    alt = impl.context.load_independent(more,model["n_grid"])
    for tag,law in (("learned",own),("independent",alt)):
        records,cost = timed(lambda:history(ctx,worlds,law,model,roots,events))
        wire,encoding = timed(lambda:[list(stream(records[i:i+128],parser.MAXIMUM)) for i in (0,128)])
        detail,times = {},{}
        parent = None
        for k in words:
            (expected,counts),reading = timed(lambda:decode(parser,wire,k))
            anchor = training["archive"].get(str(k)) if tag=="learned" else None
            (nodes,data),walking = timed(lambda:actual(ctx,worlds,actors[k],law,model,expected,parent,
                                                      trees[k],impl.w.summary,anchor))
            if k==0:
                parent = nodes
            detail[str(k)] = dict(data,reader=counts)
            times[str(k)] = dict(read=reading,walk_and_reconcile=walking)
            print(tag,k,data["counts"],flush=True)
        result[tag] = dict(per_word=detail,frames=[len(x) for x in wire],
                           digest=sha256(json.dumps(wire,sort_keys=True).encode()).hexdigest())
        clock[tag] = dict(bottom_up=cost,encoding=encoding,cases=times)
    require(all(result["learned"]["per_word"][str(k)]["trace"]==
                result["independent"]["per_word"][str(k)]["trace"] for k in words),"policy changed")
    return dict(revision=HEAD,worlds=len(worlds),controls=controls,archives=recipes,laws=result,
                new_worlds=0,actual_upstream_inputs=0,adoptions=0),dict(laws=clock,capture=capture_time)


def run(a):
    with reader(Path(os.environ["M23"])/"e6_selected_actor_distribution") as (parser,hand):
        with models(a) as (assets,_):
            data,clock = evaluate(a,assets,parser)
            data["hand"] = hand
            return data,clock


if __name__=="__main__":
    a = parse()
    (data,times),full = timed(lambda:run(a))
    save(a.out,"results.json",data)
    save(a.out,"time.json",dict(times,full=full))
