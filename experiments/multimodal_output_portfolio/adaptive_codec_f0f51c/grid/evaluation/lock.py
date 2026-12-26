"""Estimate on dev files. Freeze a batch policy before touching final targets."""

import argparse
import os

from pathlib import Path
import numpy as np

import certificate
import menu
import outcome_table as market
import pricing

import holdout as h
import score


def calibrate(base,actual,heads):
    b,z=base["root"],base["signal"]
    out={"market":market.calibrate(b,z,actual["quality"][:,:,:4])}
    if heads:
        _,_,u=menu.delivered(base["quality"][:,:,:4],actual["quality"][:,:,:4])
        for unit in ("rule","event"):
            prior,table=menu.table(b,z,u,unit=unit)
            out[unit]=dict(signals=prior.tolist(),table=table.tolist())
    return out


def decide(counts,tables):
    plans={"market":market.quote(counts,tables["market"])}
    for unit in ("rule","event"):
        if unit not in tables:
            continue
        prior,table=(np.asarray(tables[unit][k]) for k in ("signals","table"))
        plans[unit]={k:pricing.solve(counts,prior,table,k) for k in menu.MENUS}
    verify(counts,tables,plans)
    return plans


def verify(counts,tables,plans):
    if set(tables)!=set(plans):
        raise ValueError("unpriced strategy")
    for unit,trial in plans.items():
        a,u=(tables[unit][key] for key in ("signals","table"))
        if unit=="market":
            record=trial["allocation"]
            market.marginal(counts,trial)
            if certificate.limits(record,a,u)!=trial["limits"]:
                raise ArithmeticError("market bounds")
        else:
            if unit not in ("rule","event") or set(trial)!=set(menu.MENUS):
                raise ValueError("strategy")
            for label,r in trial.items():
                if (
                    r["scope"]!=label or r["counts"]!=list(counts)
                    or pricing.bound(r,a,u)!=r["limits"]
                ):
                    raise ArithmeticError("output bounds")
                pricing.marginal(r)


def tables(home,workspace):
    seal=h.locked(home,workspace)
    if (workspace/"counts.json").exists():
        raise ValueError("prefix already consulted")
    models=h.read(home/"models.json")["models"]
    base,note=score.load(workspace,"dev","base",seal)
    if note["model"]!=h.read(h.REF)["gauge"]:
        raise ValueError("dev reference")
    fitted,inputs={},{"base":note["archive"]}
    for name in h.SLOTS:
        actual,note=score.load(workspace,"dev",name,seal)
        if note["model"]!=models[name]:
            raise ValueError("candidate identity")
        fitted[name]=calibrate(base,actual,name.endswith("HP"))
        inputs[name]=note["archive"]
    return h.save(workspace/"tables.json",dict(protocol=seal,fitted=fitted,inputs=inputs))


def export_prefix(home,assets,workspace,media):
    # Read the selected rows and only expose 0.8 s to the common reference.
    seal=h.locked(home,workspace)
    if h.read(workspace/"tables.json")["protocol"]!=seal:
        raise ValueError("finish fitting first")
    audio=[]
    video=[]
    for n in h.rg.c.GROUPS["final"]:
        for i in range(16):
            path=media/f"speaker{n:02d}"/f"batch{i:02d}.npz"
            with np.load(path,allow_pickle=False) as bank:
                if bank["version"].item()!=h.rg.x.code():
                    raise ValueError("media code")
                mask=bank["good"]
                audio.append(bank["wav"][mask,:4])
                video.append(bank["frames"][mask,:4])
    a,v=np.concatenate(audio),np.concatenate(video)
    if len(a)!=h.read(h.PANEL)["split"]["final"]["usable"]:
        raise ValueError("cohort count")
    b,draft=h.prefix(a,v,assets)
    # A private prefix digest verifies the cohort at service startup. Only
    # the four counts will be passed to the optimization routines.
    record=dict(
        protocol=seal,counts=np.bincount(b,minlength=4).tolist(),
        digests=h.stamp({"root":b,"draft":draft}),
        prefix=h.stamp({"audio":a,"video":v}),
    )
    return h.save(workspace/"counts.json",record)


def lock(home,workspace):
    seal=h.locked(home,workspace)
    directory=h.read(workspace/"counts.json")
    census=directory["counts"]
    library=h.read(workspace/"tables.json")
    if (
        directory["protocol"]!=seal or library["protocol"]!=seal
        or set(library["fitted"])!=set(h.SLOTS)
    ):
        raise ValueError("input set")
    plans={}
    for name in h.SLOTS:
        table=library["fitted"][name]
        required={"market","rule","event"} if name.endswith("HP") else {"market"}
        if set(table)!=required:
            raise ValueError("menus")
        plans[name]=decide(census,table)
    receipt=dict(
        protocol=seal,prefix=h.rg.sha(workspace/"counts.json"),counts=census,
        tables=h.rg.sha(workspace/"tables.json"),plans=plans,
        baseline=["stop","half without replacement","voice only","no revision"],
        failure_seed=h.FAIL_SEED,assignment_seed=h.PLAN_SEED,
    )
    identity=h.save(workspace/"policies.json",receipt)
    if h.validate_plan(workspace)!=receipt:
        raise ArithmeticError("reopened policies")
    return identity


def run(op,home,assets,workspace,media):
    if op=="seal":
        return h.seal(home,assets,workspace)
    if op=="tables":
        return tables(home,workspace)
    if op=="prefix":
        return export_prefix(home,assets,workspace,media)
    if op=="lock":
        return lock(home,workspace)
    raise ValueError(op)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("op",choices=("seal","tables","prefix","lock"))
    for key in ("home","assets","workspace","media"):
        p.add_argument(key,type=Path)
    os.umask(0o077)
    print(run(**vars(p.parse_args())))
