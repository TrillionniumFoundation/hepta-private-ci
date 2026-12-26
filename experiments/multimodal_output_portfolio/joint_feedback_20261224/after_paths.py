"""Represent combinations of policies protected through different settlement dates."""
import json
from pathlib import Path

import numpy as np
from after_opt import remaining
from av_data import digest
from bank_policy import index, paths
from cross_actor_mix import locks
from cross_mix import ORDER
from cross_paths import full, sample, table
from debit import UNIT
from resource_opt import C, require
from room import CAP

NAMES = list(ORDER)+[f"p{k}_{tag}" for k in (1, 2, 3) for tag in ORDER[1:]]
FAMILY = dict(prior=list(range(7)), protect=[0, *range(7, 25)], all=list(range(25)))
DATES = np.repeat(np.arange(4), [2, 4, 8, 16])


def frozen(root):
    book = json.loads(Path("after-freeze.json").read_bytes())
    require(all(digest(k) == v for k, v in book["sources"].items()), "frozen after")
    return (*locks(root), book)


def entry(root, tables, subset, anchor, name, fold=8):
    if name in ORDER:
        return table(root, f"{subset}_{anchor}_{name}", tables, None if fold == 8 else fold)
    k, tag = name.split("_", 1)
    key = f"{k}_{subset}_{anchor}_{tag}"
    f = root/"after"/f"{key}-{fold}.npy"
    require(digest(f) == tables[2]["models"][key]["tables"][fold], "after table")
    return np.load(f, allow_pickle=False)


def exact(ref, k):
    """Reconstruct the exact rational numerator from actually posted prefix debits."""
    units = np.floor(ref[:, :k]*UNIT).astype(np.int64).sum(1)
    vals = np.minimum(15*(UNIT-units), CAP-(units @ C.astype(np.int64))[:, None])
    require(vals.min() >= 0 and vals.max() <= CAP, "room")
    return vals/CAP


def checked(a):
    require(np.isfinite(a).all() and a.min() >= 0. and a.sum((1, 3)).max() <= 1.+1.e-10
            and (a.sum((1, 3)) @ C).max() <= 15.+1.e-10, "budget")
    return a


def candidates(root, tables, subset, anchor, d, fold=8):
    prior = full(root, subset, anchor, d, tables, None if fold == 8 else fold)
    data = list(prior.transpose(1, 0, 2, 3, 4))
    j = "RLH".index(anchor)
    ref = d["shadow"][:, :, j-1]
    for name in NAMES[7:]:
        k, mode, _ = name.split("_")
        k = int(k[1])
        u = entry(root, tables, subset, anchor, name, fold)
        size = 4 if mode == "single" else 30
        nodes = index(d["dist"], mode)
        v = u[:-size].reshape(size, 4, 3)[nodes]*remaining(ref, k)[:, None, :, None]
        phi = u[-size:][nodes]
        phi[:, :k] = 1.
        v[:, :, :, j] += phi[:, :, None]*ref
        require(np.array_equal(v[:, :k], data[0][:, :k]), "prefix")
        data.append(checked(v))
    return np.stack(data, 1)


def out_of_fold(root, tables, subset, anchor, d):
    out = np.full((len(d["ids"]), 25, 4, 4, 3), np.nan)
    people = np.unique(d["ids"])
    require(len(people) == 8, "folds")
    for j, who in enumerate(people):
        mask = d["ids"] == who
        out[mask] = candidates(root, tables, subset, anchor, sample(d, mask), j)
    require(np.isfinite(out).all(), "held paths")
    return out


def compile_plan(root, tables, subset, anchor, ratios):
    require(ratios.shape == (25,) and ratios.min() >= 0. and abs(ratios.sum()-1.) < 1.e-10,
            "capital weights")
    coeff = np.zeros((4, 30, 4, 3))
    keep = np.full(30, ratios[0])
    route = index(paths(), "feedback")
    for i in np.flatnonzero(ratios[1:])+1:
        name = NAMES[i]
        u = entry(root, tables, subset, anchor, name)
        k = 0 if i < 7 else int(name[1])
        size = 4 if "single" in name else 30
        nodes = DATES if size == 4 else np.arange(30)
        x = u[:-size].reshape(size, 4, 3)[nodes]
        phi = u[-size:][nodes]
        spent = x[route].sum((1, 3))
        peak = phi[route].max(1)
        require(u.min() >= 0. and not x[DATES < k].any() and not phi[DATES < k].any()
                and (spent+peak[:, None]).max() <= 1.+1.e-10
                and (spent @ C+15.*peak).max() <= 15.+1.e-10, "all histories")
        phi[DATES < k] = 1.
        coeff[k] += ratios[i]*x
        keep += ratios[i]*phi
    active = np.flatnonzero(ratios[1:])+1
    first = min(([0 if i < 7 else int(NAMES[i][1]) for i in active]), default=4)
    keep[DATES < first] = 1.
    return coeff, keep


def orders(d, anchor, plan, actual=0):
    coeff, keep = plan
    slot = "RLH".index(anchor)
    ref = d["shadow"][:, :, slot-1]
    node = index(d["dist"], "feedback")
    a = coeff[0][node]
    for k in range(1, 4):
        if actual:
            require(k == actual or not coeff[k].any(), "standalone prefix")
        factor = exact(ref, k) if k == actual else remaining(ref, k)
        a += coeff[k][node]*factor[:, None, :, None]
    a[:, :, :, slot] += keep[node][:, :, None]*ref
    if actual:
        a[:, :actual] = np.floor(a[:, :actual]*UNIT)/UNIT
    return checked(a)


def strategies(fit, subset, anchor):
    for i, name in enumerate(NAMES[7:], 7):
        yield name, np.eye(25)[i], int(name[1])
    for group, members in FAMILY.items():
        for objective in ("fixed", "floor"):
            key = f"{subset}_{anchor}_{group}_{objective}"
            w = np.zeros(25)
            w[members] = fit["models"][key]["x"]
            yield group+"_"+objective, w, 0
