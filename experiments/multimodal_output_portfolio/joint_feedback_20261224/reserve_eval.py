"""Transfer the frozen retention policies and compare with each exact neural reference."""
from hashlib import sha256
import json
import os
from pathlib import Path
import numpy as np

from av_data import digest, dump
from bank_data import raw, read
from bank_eval import actions, compare_single, summarize
from bank_opt import deliver
from dates_eval import compare
from dates_opt import Process
from debit import UNIT
from reserve_opt import Reserve, tasks
from resource_opt import require


def comparison(ids, result, other):
    score, loss, _ = result
    base, costs, _ = other
    row = compare(score, base, ids)
    gains, all_heads = [], 0
    for person in np.unique(ids):
        ix = ids == person
        diff = compare_single(score[ix])-compare_single(base[ix])
        gains.append(diff)
        all_heads += int(diff > 1.e-12 and ((loss[ix]-costs[ix]).mean((0, 1)) <= 1.e-12).all())
    row.update(floor=min(gains), best=max(gains), simultaneous=all_heads)
    return row


def get(root, key, spec, d, frozen):
    path = root/"retention"/(key+"-final.npy")
    require(digest(path) == frozen["models"][key]["table"], "table")
    x = np.load(path, allow_pickle=False)
    p = Reserve(d, *spec)
    require(p.violation(x) < 1.e-10, "all histories")
    return p, x


def summary(ids, pack, scale, law=None):
    summary = {}
    for name, row in pack.items():
        if name in ("L", "H") or name.startswith("bank_"):
            continue
        anchor, mode, obj = name.split("_")
        value = summarize(ids, *row, scale, law)
        policy = "bank_"+mode+"_"+("fixed" if obj == "fixed" else "forward")
        value["reference"] = comparison(ids, row, pack[anchor])
        value["portfolio"] = comparison(ids, row, pack[policy])
        if mode == "feedback":
            value["shared"] = comparison(ids, row, pack[name.replace("feedback", "single")])
        summary[name] = value
    return dict(rows=len(ids), people=len(np.unique(ids)), policies=summary,
                anchors={k: summarize(ids, *v, scale, law) for k, v in pack.items() if k not in summary})


def run(root):
    frozen = json.loads(Path("reserve-freeze.json").read_bytes())
    require(all(digest(k) == v for k, v in frozen["inputs"].items()), "bindings")
    full = raw(root, "outer")
    total = len(full["ids"])
    old = json.loads(Path("bank-freeze.json").read_bytes())
    merged, panels = {}, {}
    for subset in ("ordinary", "script"):
        d = read(root, "outer", subset)
        entries, extra = {}, {}
        for tag, group, a in actions(d, subset, old, root):
            if group != "RLH" or tag.startswith("empty_"):
                continue
            obj, mode, _ = tag.split("_")
            entries["bank_"+mode+"_"+obj] = deliver(d["prior"], d["y"], d["offers"], a, d["scale"])[:3]
        for key, spec in tasks():
            if spec[0] != subset:
                continue
            p, x = get(root, key, spec, d, frozen)
            name = "_".join(spec[1:])
            if spec[1] not in entries:
                entries[spec[1]] = deliver(d["prior"], d["y"], d["offers"],
                                           p.increments(p.hold), d["scale"])[:3]
            a = p.increments(x)
            entries[name] = deliver(d["prior"], d["y"], d["offers"], a, d["scale"])[:3]
            require(abs(p.value(x)[5]-entries[name][0]).max() < 1.e-10, "direct")
            units = np.floor(a*UNIT).astype("<u4")
            y = deliver(d["prior"], d["y"], d["offers"], units/UNIT, d["scale"])[0]
            extra[name] = dict(units=sha256(units.tobytes()).hexdigest(),
                               retained=(p.w @ x[p.cut:][p.nodes]).tolist(),
                               rounding=float(abs(y-entries[name][0]).max()))
        stats = summary(d["ids"], entries, d["scale"], Process(d))
        stats["deployment"] = extra
        panels[subset] = stats
        for key, row in entries.items():
            if key not in merged:
                merged[key] = [np.full((total, *v.shape[1:]), np.nan) for v in row]
            for dest, src in zip(merged[key], row, strict=True):
                dest[d["ix"]] = src
    require(all(np.isfinite(z).all() for entry in merged.values() for z in entry), "all rows")
    panels["all"] = summary(full["ids"], merged, d["scale"])
    previous = json.loads(Path("bank-results.json").read_bytes())["groups"]
    for group, values in panels.items():
        for tag, row in values["anchors"].items():
            if tag in ("L", "H"):
                key = "original_"+tag
            else:
                _, mode, obj = tag.split("_")
                key = obj+"_"+mode+"_RLH"
            require(abs(row["ce"]-previous[group]["models"][key]["ce"]) < 1.e-11, "old comparison")
    return dict(groups=panels, sources={k: digest(k) for k in (
        "reserve-freeze.json", "reserve_eval.py", "bank-outer-data.json", "bank-results.json",
        "bank_policy.py", "bank_eval.py")})


if __name__ == "__main__":
    result = run(Path(os.environ["AV_CACHE"]))
    dump(Path("reserve-results.json"), result)
    for key, row in result["groups"]["all"]["policies"].items():
        ref = row["reference"]
        print(key, round(row["ce"], 6), round(ref["delta"], 7), ref["win"], round(ref["floor"], 6))
