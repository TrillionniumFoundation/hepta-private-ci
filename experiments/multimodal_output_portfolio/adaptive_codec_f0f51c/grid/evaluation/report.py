"""Estimate fixed-policy performance. Actor bootstrap reuses a common ordered draw."""

import argparse
import os
from pathlib import Path

import numpy as np

import holdout as h
import lock
import omission
import outcome_table as risk
import paired_loss as tighter
import score
import settle


def pool(base,people,obs,draws):
    if any(t.utility.shape!=base["root"].shape for t in obs):
        raise ValueError("records")
    mass=[]
    rows=None
    for outcome in obs:
        cur,total=risk.aggregate(base["actor"],base["root"],base["signal"],outcome.utility,people)
        if rows is not None and not np.array_equal(rows,cur):
            raise ValueError("unpaired")
        rows=cur
        mass.append(total)
    rows=rows.astype(np.int64)
    m=np.stack(mass)
    value=risk.risk(np.tile(rows.sum(0),(len(obs),1)),m.sum(1))
    boots=np.stack([risk.draw(rows,t,draws) for t in m])
    stats=np.stack([o.stats.mean(0) for o in obs])
    kernel=np.stack([o.kernel for o in obs])
    simple=np.array([o.utility.mean() for o in obs])
    return dict(
        value=value,samples=boots,stats=stats,mean_U=simple,
        counts=rows.sum(0).reshape(4,4),mass=m.sum(1).reshape(len(obs),4,4),kernel=kernel,
        # Keep the individual speaker rows private. These sums allow an independent
        # internal reconstruction of all bootstrap statistics.
        rows=rows,actor_mass=m,
    )


def contrast(parent,child):
    out=risk.contrast(parent["value"]-child["value"],parent["samples"]-child["samples"])
    out["delta"]=(parent["stats"]-child["stats"]).mean(0).tolist()
    return out


def uncertainty(observed,anchor,controls,common,extra):
    grid=omission.layout(extra)
    curves={}
    for k in (anchor,*controls):
        t=observed[k]
        curves[k]=omission.envelope(t["counts"],t["mass"],t["kernel"].sum(-1),grid)
    images={}
    base=observed[anchor]
    for name in controls:
        candidate=observed[name]
        limits=omission.interval(curves[anchor],curves[name],grid)
        images[name]={"independent":limits}
        if name in common:
            joint=tighter.paired(
                base["counts"],(base["mass"],base["kernel"]),
                (candidate["mass"],candidate["kernel"]),grid,
            )
            if joint[0]<limits[0]-1e-12 or joint[1]>limits[1]+1e-12:
                raise ArithmeticError("common-output relaxation")
            images[name]["shared"]=joint
    return images


def summary(base,people,panels,extra,private):
    weights=risk.resamples(len(people))
    note={}
    for label in ("market","rule","event"):
        batches=[panel[label] for panel in panels]
        anchor="HP" if label=="market" else "full"
        fields=settle.CORE if label=="market" else settle.EXTRA
        grouped={k:pool(base,people,[part[k] for part in batches],weights) for k in batches[0]}
        record={}
        ref=grouped[anchor]
        for k,t in grouped.items():
            if t["stats"].shape!=(len(panels),len(fields)):
                raise ValueError("metric columns")
            if not np.array_equal(t["rows"],ref["rows"]):
                raise ValueError("unpaired")
            record[k]=dict(J=float(t["value"].mean()),J_seeds=t["value"].tolist(),
                           mean_U=float(t["mean_U"].mean()),metrics=t["stats"].mean(0).tolist())
            private[label+"_"+k+"_seed_fields"]=t["stats"]
            private[label+"_"+k+"_actor_mass"]=t["actor_mass"]
        tests={k:contrast(ref,t) for k,t in grouped.items() if k!=anchor}
        if label=="market":
            tests["HO_minus_HP"]=contrast(grouped["HO"],ref)
            sensitivity=uncertainty(grouped,anchor,settle.MAIN,("stop","half"),extra)
        elif label=="rule":
            sensitivity=uncertainty(grouped,anchor,settle.HEADS,settle.HEADS,extra)
        else:
            sensitivity={}
        note[label]=dict(fields=fields,methods=record,anchor=anchor,
                         differences=tests,omission=sensitivity)
        private[label+"_actor_rows"]=ref["rows"]
    a,b=note["rule"],note["event"]
    for k in ("base","voice"):
        if a["methods"][k]!=b["methods"][k]:
            raise ArithmeticError("controls")
    main=note["market"]["differences"]
    passed={k:main[k]["one_sided"]>0 for k in settle.MAIN}
    note["decision"]={
        "gate":passed,"two_simple_rules":passed["stop"] and passed["half"],
        "training":passed["HS"],"dynamics":passed["FP"] and passed["RP"],
    }
    private["bootstrap"]=weights
    return note


def fit_one(base,inputs,pricing):
    return settle.batch(base,inputs,pricing)


def run(home,workspace):
    h.locked(home,workspace)
    fixed=h.validate_plan(workspace)
    confirm=h.rg.sha(workspace/"policies.json")
    tables=h.read(workspace/"tables.json")["fitted"]
    models=h.read(home/"models.json")["models"]
    base,first=score.load(workspace,"final","base",confirm)
    if first["model"]!=h.read(h.REF)["gauge"]:
        raise ValueError("reference")
    if np.bincount(base["root"],minlength=4).tolist()!=fixed["counts"]:
        raise ValueError("census")
    people=h.rg.c.GROUPS["final"]
    inventory=h.read(h.PANEL)["split"]["final"]
    extra=inventory["chosen"]-inventory["usable"]
    inputs={"base":first}
    cells=[]
    for seed in h.SEEDS:
        trial={}
        orders={}
        for arm in h.ARMS:
            k=str(seed)+arm
            trial[arm],note=score.load(workspace,"final",k,confirm)
            if models[k]!=note["model"]:
                raise ValueError("trained weights")
            orders[arm]=fixed["plans"][k]
            lock.verify(fixed["counts"],tables[k],orders[arm])
            inputs[k]=note
        cells.append(fit_one(base,trial,orders))
    private={}
    report=summary(base,people,cells,extra,private)
    ledger=h.pack(workspace/"private_statistics.npz",private)
    sources={f:h.rg.sha(h.HERE/f) for f in ("settle.py","report.py")}
    result=dict(
        methods=report,policy_digest=confirm,rows_digest=ledger,source=sources,
        files=sum(t["files"] for t in inputs.values()),
        bytes=sum(t["bytes"] for t in inputs.values()),
        evaluated={k:{a:v[a] for a in ("files","bytes","wall_seconds","cpu_seconds","archive")}
                   for k,v in inputs.items()},
        tests=32768,draw_seed=919701,actors=len(people),extra=extra,
    )
    print(h.save(workspace/"results.json",result),report["decision"],flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("home",type=Path)
    p.add_argument("workspace",type=Path)
    os.umask(0o077)
    run(**vars(p.parse_args()))
