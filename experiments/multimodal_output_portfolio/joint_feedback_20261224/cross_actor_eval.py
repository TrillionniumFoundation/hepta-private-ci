"""Collapse seven capital paths to one causal retention table and transfer it unchanged."""
from hashlib import sha256
from itertools import product
import json
import os
from pathlib import Path
import numpy as np

from av_data import digest, dump
from bank_data import raw, read
from bank_eval import summarize
from bank_opt import deliver
from bank_policy import index, paths
from cross_actor_mix import locks
from cross_mix import combine, ORDER
from cross_paths import full, order, support, table, diagnostics
from debit import UNIT
from reserve_eval import comparison
from resource_opt import C, require


def reduce_table(root, locks, subset, anchor, ratios):
    """Embed shared schedules in the history tree. No production at the evaluation labels."""
    require(ratios.shape == (7,) and ratios.min() >= 0. and abs(ratios.sum()-1.) < 1.e-10,
            "capital")
    values = []
    for tag in ORDER:
        if tag == "hold":
            row = np.r_[np.zeros(360), np.ones(30)]
        else:
            row = table(root, f"{subset}_{anchor}_{tag}", locks)
        if tag.startswith("single"):
            repeat = np.repeat(np.arange(4), [2, 4, 8, 16])
            row = np.r_[row[:-4].reshape(4, 12)[repeat].ravel(), row[-4:][repeat]]
        values.append(row)
    coeff = ratios @ np.stack(values)
    bookings, keep = coeff[:360].reshape(30, 4, 3), coeff[360:]
    routes = index(paths(), "feedback")
    used = bookings[routes].sum((1, 3))
    peak = keep[routes].max(1)
    require(coeff.min() >= 0. and (used+peak[:, None]).max() <= 1.+1.e-10
            and (used @ C+15*peak).max() <= 15.+1.e-10, "uniform reserve")
    return coeff


def policies():
    for anchor, fit, objective in product(("L", "H"), ("excluded", "reused"), ("floor", "fixed")):
        yield f"{anchor}_feedback_{fit}_{objective}", (anchor, fit, objective)


def pack(ids, data, scale):
    rows = {}
    for key, (anchor, method, obj) in policies():
        row = summarize(ids, *data[key], scale)
        row["base"] = comparison(ids, data[key], data[anchor+"_hold"])
        row["shared"] = comparison(ids, data[key], data[anchor+"_single_"+obj])
        row["feedback"] = comparison(ids, data[key], data[anchor+"_feedback_"+obj])
        if method == "excluded":
            row["reused"] = comparison(ids, data[key], data[key.replace("excluded", "reused")])
        rows[key] = row
    return dict(policies=rows, rows=len(ids), people=len(np.unique(ids)))


def run(root):
    frozen = json.loads(Path("cross-mix-freeze.json").read_bytes())
    require(all(digest(k) == v for k, v in frozen["sources"].items()), "fixed shares")
    tables = locks(root)
    data = raw(root, "outer")
    merged, groups, pricing = {}, {}, {}
    for subset in ("ordinary", "script"):
        d = read(root, "outer", subset)
        reference = read(root, "cal", subset)
        counts = support(reference, d)
        control, detail, cache = {}, {}, {}
        for anchor in ("L", "H"):
            a = full(root, subset, anchor, d, tables)
            cache[anchor] = a
            for j, tag in enumerate(ORDER):
                control[anchor+"_"+tag] = deliver(d["prior"], d["y"], d["offers"],
                                                    a[:, j], d["scale"])[:3]
            pricing[subset+"_"+anchor] = diagnostics(d, a, counts)
        for key, (anchor, method, obj) in policies():
            tag = f"{subset}_{anchor}_{method}_{obj}"
            ratios = np.array(frozen["models"][tag]["x"])
            coeff = reduce_table(root, tables, subset, anchor, ratios)
            plan = order(d, anchor, "feedback", coeff)
            expected = combine(cache[anchor], ratios)
            error = float(abs(plan-expected).max())
            require(error < 1.e-11, "capital representation")
            control[key] = deliver(d["prior"], d["y"], d["offers"], plan, d["scale"])[:3]
            units = np.floor(plan*UNIT).astype("<u4")
            y = deliver(d["prior"], d["y"], d["offers"], units/UNIT, d["scale"])[0]
            detail[key] = dict(units=sha256(units.tobytes()).hexdigest(), error=error,
                               rounding=float(abs(y-control[key][0]).max()))
        groups[subset] = pack(d["ids"], control, d["scale"])
        groups[subset]["trace"] = detail
        for key, row in control.items():
            if key not in merged:
                merged[key] = [np.full((len(data["ids"]), *t.shape[1:]), np.nan) for t in row]
            for dest, t in zip(merged[key], row):
                dest[d["ix"]] = t
    require(all(np.isfinite(x).all() for row in merged.values() for x in row), "coverage")
    groups["all"] = pack(data["ids"], merged, d["scale"])
    return dict(groups=groups, history=pricing, sources={k: digest(k) for k in (
        "cross-mix-freeze.json", "cross_actor_eval.py", "reserve_eval.py",
        "reserve-results.json", "bank-outer-data.json")})


if __name__ == "__main__":
    result = run(Path(os.environ["AV_CACHE"]))
    dump(Path("cross-actor-results.json"), result)
    for key, v in result["groups"]["all"]["policies"].items():
        print(key, round(v["ce"], 8), round(v["base"]["delta"], 7), v["base"]["win"])
