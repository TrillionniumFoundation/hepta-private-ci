"""Use all legal rules at least once. This hardware test never estimates quality."""

import json
from pathlib import Path

import numpy as np
import roster_grid

import decision
import delivery_log
import live_io

GRID = Path(__file__).resolve().parents[1]
TAG = "grid-3-service-fixture-v1"
COINS = 120415


def source(metadata, media):
    raw, spec, _ = roster_grid.roster(metadata, media, [3])
    if 3 not in roster_grid.c.GROUPS["train"] or spec["usable"] != 128:
        raise ValueError("training fixture")
    return raw


def model(folder, assets, family):
    trials = json.loads((GRID/"training/preserved_v1.json").read_text())["trial"]
    return live_io.Generator(
        folder, assets, assets/"17HP-market1.npz", trials["17HP"]["weights_sha256"],
        "H", family
    )


def plan(roots, family):
    counts = np.bincount(roots,minlength=4)
    n = len(roots)
    if family == "heads":
        fees = decision.pricing.menu.COST
        extra = 82
        budget = n
    else:
        fees = decision.contracts.COST
        extra = 4
        budget = n // 2
    # Cover all columns once. Spend remaining pairs on a two-purchase rule.
    left = budget - sum(fees)
    series = list(range(len(fees))) + [extra] * (left//2) + [1] * (left%2)
    if left<0 or len(series)>n:
        raise ValueError("insufficient cohort")
    series.extend([0]*(n-len(series)))
    np.random.default_rng(714).shuffle(series)
    mat = np.zeros((4,len(fees)),dtype=int)
    for b,j in zip(roots,series,strict=True):
        mat[b,j]+=1
    return {
        "scope":"full", "counts":counts.tolist(),"budget":budget,
        "tickets":[2**32],"histograms":[mat.tolist()]
    }


def reopen(folder, assets, native, family, fresh=False):
    service = model(folder,assets,family)
    file = folder / f"{family}.db"
    schedule = decision.Schedule(family,native,plan(service.roots,family),service.roots,405)
    log = delivery_log.Log(file,schedule,service.release,new=fresh)
    return file,service,log,live_io.Provider(folder,service.tag)


def create(folder, metadata, media):
    raw = source(metadata,media)
    draws = np.random.default_rng(COINS).integers(8,size=(256,2))
    live_io.store(folder,raw["audio"][:,:7],raw["video"][:,:7],draws!=0,TAG)


def target(log, stage):
    first = 82 if log.schedule.family == "heads" else 4
    ids = [i for i,(j,_) in enumerate(log.schedule.assign) if j == first]
    coins = np.random.default_rng(COINS).integers(8,size=(256,2))
    if stage == "failure":
        return next(i for i in ids if not coins[i,0])
    if stage == "success":
        return next(i for i in ids if coins[i].all())
    if stage == "terminal":
        return next(i for i,(j,_) in enumerate(log.schedule.assign) if j == (1 if log.schedule.family == 'heads' else 0))
    raise ValueError(stage)
