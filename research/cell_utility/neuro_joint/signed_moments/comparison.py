"""Task-aligned withdrawal, retained graph-dependent corrections and changed hidden gates."""
from dataclasses import dataclass
import numpy as np

from ..amplitude import optimizer as opt
from ..amplitude.signals import check
from ..cadence import stream
from ..edge_replay import events, ticks
from ..native_edit import engine as en
from . import matrix as mat


@dataclass(frozen=True)
class Current:
    data:events.Events
    graph:events.Graph
    cache:np.ndarray
    x:np.ndarray
    lag:np.ndarray


@dataclass(frozen=True)
class Delta:
    retained:slice
    deleted:np.ndarray
    changed:np.ndarray
    replace:np.ndarray


def prepare(dll,groups,roster,before,anchor):
    start=en.mark()
    if before is None:
        data=events.prepare(groups,roster[:81])
    else:
        data,rows=before.data.remove(anchor)
        deleted=(np.arange(rows.start) if anchor else np.arange(rows.stop,len(before.data.y)))
    records=en.duration(start)
    start=en.mark()
    lag=np.roll(data.raw.astype(float),1,axis=0)
    lag[np.cumsum(data.lengths)-data.lengths]=0.
    lag_timing=en.duration(start)
    start=en.mark()
    if before is None:
        graph=events.initial(data)
        cache,counts=ticks.heat(dll,data.raw,data.lengths,graph.edges)
        edits=None
    else:
        graph=before.graph.remove(anchor)
        cache,counts=ticks.heat(dll,data.raw,data.lengths,graph.edges,before.graph.edges,
                                before.cache[rows].copy(),"patch")
        changed=(np.flatnonzero(np.any(before.cache[rows,1]!=cache[:,1],axis=1))
                 if not np.array_equal(graph.edges,before.graph.edges) else np.empty(0,dtype=int))
        edits=Delta(rows,deleted,changed,np.r_[deleted,changed+rows.start])
    x=ticks.channels(data.raw,data.lengths,cache)
    graph_timing=en.duration(start)
    check(np.array_equal(x[:,1],lag))
    if before is not None:
        check(np.array_equal(before.lag[rows],lag))
        check(len(changed)==counts["changed"] and np.array_equal(before.data.y[rows],data.y))
    state=Current(data,graph,cache,x,lag)
    return state,edits,dict(records=records,lag=lag_timing,graph=graph_timing,changes=counts["changed"],
                            graph_bytes=data.storage+graph.storage+cache.nbytes+x.nbytes,
                            lag_bytes=data.storage+lag.nbytes)


def update_tables(row,before,edit,tables):
    results,costs={},{}
    for i in range(3):
        for kind in mat.KINDS[i:]+mat.KINDS[:i]:
            x=row.lag if kind=="lag" else row.x
            remove=insert=None
            if edit is not None:
                old=before.lag if kind=="lag" else before.x
                remove=((old,before.data.y),edit.deleted if kind=="lag" else edit.replace)
                insert=None if kind=="lag" else edit.changed
            for mode in mat.MODES[i:]+mat.MODES[:i]:
                key=(kind,mode)
                start=en.mark()
                fit=mat.fit(kind,mode,x,row.data.y,tables.get(key),remove,insert)
                spent=en.duration(start)
                if key in results:
                    check(np.array_equal(results[key][1],fit[1]))
                results[key]=fit
                costs.setdefault(key,[]).append(spent)
    return results,{k:stream.summary(v) for k,v in costs.items()}


def nonlinear(dll,row):
    results={}
    for idx in range(3):
        for method in (("bp","edit") if idx%2==0 else ("edit","bp")):
            start=en.mark()
            with en.Engine(dll) as app:
                app.add(row.x,row.data.y)
                weights,report=stream.gate(app,method)
                elapsed=en.duration(start)
                data=results.setdefault(method,dict(weights=weights,meta=report,clocks=[],bytes=app.stats()["array_bytes"]))
                check(np.array_equal(weights,data["weights"]))
                data["clocks"].append(elapsed)
    check(abs(results["bp"]["meta"]["target"]-results["edit"]["meta"]["target"])<1e-7)
    for value in results.values():
        value["timing"]=stream.summary(value.pop("clocks"))
    return results


def units(x,p):
    inputs=opt.Inputs(*(x[:,i] for i in range(4)))
    return opt.augment(inputs.transform(p[:320].reshape(64,5))[0])


def retained_gate(row,before,edit,old_bp,bp):
    """One-step lag in the learned gate only. Exact new graph, fresh conditional head."""
    z0=units(before.x,old_bp)
    kept=units(row.x,old_bp)
    fresh=units(row.x,bp)
    change=np.zeros(len(kept),dtype=bool)
    change[edit.changed]=True
    check(np.array_equal(z0[edit.retained][~change],kept[~change]))
    removed=edit.replace
    delta=mat.form(z0,before.data.y,False).combine(mat.form(z0[removed],before.data.y[removed],False),-1)
    if len(edit.changed):
        delta=delta.combine(mat.form(kept[change],row.data.y[change],False),1)
    w=delta.solve()[0]
    full,loss,normal=mat.form(kept,row.data.y,False).solve()
    check(np.max(np.abs(w-full))<1e-8)
    altered=np.max(np.abs(kept-fresh),axis=1)
    return np.r_[old_bp[:320],full],dict(hidden_rows=int(np.sum(altered>0)),
         hidden_gt_1e_minus_8=int(np.sum(altered>1e-8)),unaffected_gt_1e_minus_8=int(np.sum((altered>1e-8)&~change)),
         largest_hidden=float(altered.max()),largest_gate=float(np.max(np.abs(old_bp[:320]-bp[:320]))),
         head_delta_error=float(np.max(np.abs(w-full))),normal=normal,
         objective=float(loss+opt.GATE*(old_bp[:320]@old_bp[:320])))


def score(panel,actions):
    ok=actions==2*panel.labels-1
    hit=np.bincount(panel.inverse,weights=ok)
    return [float(ok.mean()),float(.5*(ok[panel.labels==1].mean()+ok[panel.labels==0].mean())),
            float((hit/panel.n).mean())]


def quality(test,baseline):
    return min(v-b for tag in baseline for v,b in zip(test[tag],baseline[tag],strict=True))>=-.01


def gates(trained,panels,views,old):
    results,base={},{}
    if old is not None:
        trained=dict(trained,stale_gate=dict(weights=old[0],meta=old[1]))
    for name,val in trained.items():
        p=val["weights"]
        results[name]={k:v for k,v in val.items() if k!="weights"}
        rates,flips={},{}
        for tag,view in views.items():
            h,_=view.transform(p[:320].reshape(64,5))
            actual=np.sign(h@p[320:-1]+p[-1])
            if name=="bp":
                base[tag]=actual
            rates[tag]=score(panels[tag],actual)
            flips[tag]=int(np.sum(actual!=base[tag]))
        results[name].update(rates=rates,flips=flips,quality=quality(rates,results["bp"].get("rates",rates)))
    return results


def evaluate(row,results,costs,panels,views,baseline):
    maps={}
    for kind in mat.KINDS:
        control,w_ref,loss_ref,_=results[(kind,"exact_full")]
        g_ref,b_ref=control.real()
        train=mat.grid(row.x,kind)
        error=train@w_ref-row.data.y
        check(abs(error@error+opt.RIDGE*(w_ref@w_ref)-loss_ref)<1.e-7)
        ref={}
        test={tag:mat.grid(np.stack(view.channels(),axis=1),kind) for tag,view in views.items()}
        for tag,z in test.items():
            ref[tag]=z@w_ref
        comparisons={}
        for mode in mat.MODES:
            table,p,loss,resid=results[(kind,mode)]
            if table.exact:
                check(np.array_equal(control.gram,table.gram) and np.array_equal(control.rhs,table.rhs))
                check(np.array_equal(p,w_ref))
            g,b=table.real()
            margin=min(float(np.min(np.abs(v))) for v in ref.values())
            max_score=0.
            flips,rates={},{}
            for tag,z in test.items():
                value=z@p
                max_score=max(max_score,float(np.max(np.abs(value-ref[tag]))))
                flips[tag]=int(np.sum(np.sign(value)!=np.sign(ref[tag])))
                rates[tag]=score(panels[tag],np.sign(value))
            comparisons[mode]=dict(timing=costs[(kind,mode)],objective=loss,normal=resid,
                         gram_gap=float(np.max(np.abs(g-g_ref))),rhs_gap=float(np.max(np.abs(b-b_ref))),
                         parameter_gap=float(np.max(np.abs(p-w_ref))),loss_gap=abs(loss-loss_ref),
                         margin=margin,score_gap=max_score,flips=flips,quality=quality(rates,baseline))
        maps[kind]=dict(comparisons=comparisons,bytes=control.bytes,rates={k:score(panels[k],np.sign(v))
                                                                      for k,v in ref.items()})
    return maps
