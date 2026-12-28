"""Test fixed readout edits on historical development and three disjoint panels."""
from itertools import permutations
import sys
import numpy as np

from massive_cell import demonstrations, respond
from massive_data import dataset
from massive_guard import fourth, gate, support
from massive_match import calibration, third
from massive_match_fit import once, scoring
from massive_panel import body, digest, require
from massive_prior import external
from rank_edit import fit, stats, objective, frob

MODES = ("free","columns","anchors")


def choose(mode, state, p, z, y, x, t, owner):
    group = fit(state,p,mode)
    full = len(group.singular)
    live = state.counts>0
    raw = respond(x@p,owner)
    grid, readouts = [], []
    opt = objective(z,y,p,group.update(full))
    for r in sorted(set(k for k in (0,1,2,4,8,16,32,full) if k<=full)):
        edit = group.update(r)
        plain = group.update(r,True)
        pred = gate(raw, respond(x@(p+edit),owner),live)
        hits = (pred==t).reshape(-1,4).sum(axis=0)
        loss = objective(z,y,p,edit)
        diff = loss-opt
        simple = objective(z,y,p,plain)
        gap = float(np.sum(group.singular[r:]**2))
        anchor = frob(p[:,~live].T@edit)
        col = frob(edit[:,~live])
        require(abs(diff-gap)<1e-9 and simple+1e-9>=loss, "metric projection")
        require(mode!="anchors" or anchor<1e-11, "anchor")
        require(mode=="free" or col==0, "unobserved columns")
        grid.append(dict(r=r, dev=hits.tolist(), total=int(hits.sum()), worst=int(hits.min()),
                         objective=loss, ordinary=simple, gap=gap, residual=abs(diff-gap),
                         anchor=anchor, unsupported=col,
                         factor_words=(len(p)+p.shape[1])*r))
        readouts.append((edit,plain))
    winner = min(range(len(grid)),key=lambda i:(-grid[i]["total"],-grid[i]["worst"],grid[i]["r"]))
    regular,ordinary = readouts[winner]
    return (p+regular,p+ordinary,
            dict(rows=group.u.shape[1], cols=len(group.columns), selected=grid[winner]["r"], grid=grid))


def test_panel(data,models,net,live,owner):
    x,y = data.examples,data.y
    raw = respond(x@models["prior"],owner)
    pred = {k:gate(raw,respond(x@w,owner),live) for k,w in models.items()}
    pred["bp"] = gate(raw,respond(scoring(net,x),owner),live)
    target = pred["anchors"]
    row = {"ids":len(y)//10, "sha":digest(data.description), "methods":{}}
    for key,guess in pred.items():
        hits = (guess==y).astype(int)
        before = (raw==y).astype(int)
        require((hits[~live[y]]==before[~live[y]]).all(), "unsupported action outcome")
        delta = (target==y).astype(int)-hits
        def part(area):
            a = delta.reshape(-1,10)[:,area].sum(axis=1)
            win = int(np.sum(a>0))
            lose = int(np.sum(a<0))
            return dict(hits=int(hits.reshape(-1,10)[:,area].sum()),
                        rescued=int(np.sum(delta.reshape(-1,10)[:,area]>0)),
                        lost=int(np.sum(delta.reshape(-1,10)[:,area]<0)),
                        root_win=win, root_loss=lose, delta=int(a.sum()))
        row["methods"][key] = dict(actions=digest(guess.tolist()), by_language=hits.reshape(-1,10).sum(axis=0).tolist(),
                                    seen=part(slice(4)),new=part(slice(4,10)))
    return row


def exchanges(task,data,demo,rows,labels,p,rank):
    bags = []
    mapping = demo.peers[rows]
    require(set(mapping)=={1,2,4,8}, "four disjoint shards")
    for bit in [1,2,4,8]:
        local = mapping==bit
        bags.append(stats(data.x[rows[local]],labels[local],60))
    worst, difference = 0.,0.
    reports = []
    for leaving in [0,1,2,4,8]:
        keep, y = demo.admit(15^leaving,7)
        sub = stats(data.x[keep],y,60)
        model = fit(sub,p,"anchors")
        limit = min(rank,len(model.singular))
        ref = model.update(limit)
        error = 0.
        for order in permutations(range(4)):
            now = bags[order[0]]
            for i in order[1:]:
                now = now.combine(bags[i])
            if leaving:
                now = now.combine(bags[leaving.bit_length()-1],-1)
            require(now.size==len(y) and np.array_equal(now.counts,sub.counts), "support")
            drift = max(frob(now.gram-sub.gram),frob(now.rhs-sub.rhs))
            err = frob(ref-fit(now,p,"anchors").update(limit))
            worst = max(worst,drift)
            error = max(error,err)
        difference = max(difference,error)
        reports.append(dict(removed=leaving, examples=len(y), active=int(np.count_nonzero(sub.counts)),
                            projection=model.u.shape[1], rank=limit, drift=error))
    require(worst<1e-9 and difference<1e-9, "reconstruction")
    return dict(counts=[v.size for v in bags], stats_error=worst, update_error=difference,
                paths=120, removals=reports)


def experiment():
    task,bank = dataset()
    data = external(task)
    demo = demonstrations(task,bank)["center"]
    z,y,p,dev,truth,owner = calibration(task,data,demo)
    rows,labels = demo.admit(15,7)
    live = support(y)
    require(np.array_equal(labels,y) and live.sum()==38,"frozen support")
    base = 2*p
    state = stats(z,y,60)
    ridge = once("R",[64,2],z,y,p)[0]
    net = once("B",[64,16],z,y,p)
    free = fit(state,base,"free")
    gap = frob(ridge-base-free.update(60))
    require(gap<1e-10,"full regression")
    settings = {}
    models = dict(prior=base, ridge=ridge)
    for kind in MODES:
        exact, plain, report = choose(kind,state,base,z,y,dev,truth,owner)
        models[kind] = exact
        models[kind+"_plain"] = plain
        settings[kind] = report
    communication = exchanges(task,data,demo,rows,labels,base,settings["anchors"]["selected"])
    panels = {name:test_panel(d,models,net,live,owner)
              for name,d in [("v",data),("t",third(task)),("f",fourth(task))]}
    comparisons = {}
    for k in panels["v"]["methods"]:
        deltas = [p["methods"][k][a]["delta"] for p in panels.values() for a in ("seen","new")]
        comparisons[k] = dict(gains=deltas,dominates=min(deltas)>=0 and max(deltas)>0)
    return dict(settings=settings,full_error=gap,communication=communication,panels=panels,
                comparisons=comparisons)


if __name__=="__main__":
    sys.stdout.buffer.write(body(experiment())+b"\n")
