"""Compare locked capital and each prefix on matched data and actual ledger demand."""
from hashlib import sha256
import json
import os
from pathlib import Path

import numpy as np
from after_paths import FAMILY, candidates, compile_plan, frozen, orders, strategies
from av_data import digest, dump
from bank_data import raw, read
from bank_eval import summarize
from bank_opt import deliver
from cross_mix import combine
from dates_opt import Process
from debit import UNIT
from reserve_eval import comparison
from resource_opt import C, require


def stats(ids, paper, scale, law=None):
    controls = {k: summarize(ids, *paper[k], scale, law) for k in ("L", "H")}
    values = {}
    for key, result in paper.items():
        if key in controls:
            continue
        anchor, tag = key.split("_", 1)
        row = summarize(ids, *result, scale, law)
        row["base"] = comparison(ids, result, paper[anchor])
        if tag.startswith(("protect_", "all_")):
            row["prior"] = comparison(ids, result, paper[anchor+"_prior_"+tag.split("_")[-1]])
        elif "_feedback_" in tag:
            row["shared"] = comparison(ids, result, paper[key.replace("_feedback_", "_single_")])
        values[key] = row
    return dict(rows=len(ids), people=len(np.unique(ids)), policies=values, anchors=controls)


def measure(root, stage, tables, fit):
    raw_data = raw(root, stage)
    n = len(raw_data["ids"])
    visited = np.zeros(n, bool)
    panels, whole = {}, {}
    for subset in ("ordinary", "script"):
        d = read(root, stage, subset)
        ix = d["ix"]
        require(np.array_equal(raw_data["ids"][ix], d["ids"]) and not visited[ix].any(), "group")
        visited[ix] = True
        records, trace = {}, {}
        def evaluate(a):
            return deliver(d["prior"], d["y"], d["offers"], a, d["scale"])[:3]
        for anchor in ("L", "H"):
            paths = candidates(root, tables, subset, anchor, d)
            records[anchor] = evaluate(paths[:, 0])
            for name, ratios, k in strategies(fit, subset, anchor):
                key = anchor+"_"+name
                plan = compile_plan(root, tables, subset, anchor, ratios)
                written = orders(d, anchor, plan)
                direct = combine(paths, ratios)
                error = float(abs(written-direct).max())
                result = records[key] = evaluate(written)
                prefix = k or int(name.startswith("protect_"))
                require(error < 1.e-11 and all(np.array_equal(u[:, :prefix], v[:, :prefix])
                        for u, v in zip(result, records[anchor])), "prefix and equivalent paths")
                q = np.floor(orders(d, anchor, plan, k)*UNIT).astype("<u4")
                usage = q.astype(np.int64).sum((1, 3))
                require(usage.max() <= UNIT and (usage @ C).max() <= 15*UNIT, "posted")
                gap = float(abs(evaluate(q/UNIT)[0]-result[0]).max())
                trace[key] = dict(units=sha256(q.tobytes()).hexdigest(), error=error, rounding=gap,
                                  protected=prefix, actual=k)
        r = panels[subset] = stats(d["ids"], records, d["scale"], Process(d))
        r["trace"] = trace
        for key, row in records.items():
            if key not in whole:
                whole[key] = [np.full((n, *v.shape[1:]), np.nan) for v in row]
            for dest, val in zip(whole[key], row, strict=True):
                dest[ix] = val
        if stage == "cal":
            for name, row in r["policies"].items():
                anchor, suffix = name.split("_", 1)
                if suffix.split("_")[0] in FAMILY:
                    continue
                prefix, mode, obj = suffix.split("_")
                fit_key = f"{prefix}_{subset}_{anchor}_{mode}_{obj}"
                metric = dict(fixed=row["ce"], forward=row["forward"], floor=row["base"]["floor"])
                require(abs(tables[2]["models"][fit_key]["value"]-metric[obj]) < 1.e-10,
                        "eight actor reference")
    require(visited.all() and all(np.isfinite(s).all() for entry in whole.values() for s in entry),
            "complete panel")
    panels["all"] = stats(raw_data["ids"], whole, d["scale"])
    if stage == "outer":
        old = json.loads(Path("cross-actor-results.json").read_bytes())["groups"]
        for name, panel in panels.items():
            for key, row in panel["policies"].items():
                if "_prior_" in key:
                    ref = old[name]["policies"][key.replace("_prior_", "_feedback_excluded_")]
                    require(abs(row["ce"]-ref["ce"]) < 1.e-10, "prior capital")
    return panels


def run(root):
    mix = json.loads(Path("after-mix-freeze.json").read_bytes())
    require(all(digest(k) == v for k, v in mix["sources"].items()), "frozen")
    tables = frozen(root)
    return dict(cal=measure(root, "cal", tables, mix), outer=measure(root, "outer", tables, mix),
                sources={k: digest(k) for k in (
                    "after-mix-freeze.json", "after_eval.py", "bank-outer-data.json",
                    "cross-actor-results.json", "bank_eval.py", "reserve_eval.py", "dates_opt.py")})


if __name__ == "__main__":
    os.umask(0o077)
    result = run(Path(os.environ["AV_CACHE"]))
    dump(Path("after-results.json"), result)
    for key, r in result["outer"]["all"]["policies"].items():
        b = r["base"]
        print(key, "%.7f" % r["ce"], "%.7f" % b["delta"], b["win"], "%.7f" % b["floor"])
