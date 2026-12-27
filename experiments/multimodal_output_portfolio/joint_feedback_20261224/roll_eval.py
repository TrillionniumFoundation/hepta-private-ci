"""Locked reissue comparisons with separate paid strengths and content swaps."""
from itertools import product
import json
import os
from pathlib import Path
import time

import numpy as np
import torch
from av_data import digest, dump, weights
from av_opt import ETA
from bank_data import raw, read
from bank_eval import summarize
from condition_eval import load as old
from dates_eval import actual, compare
from dates_opt import Process
from debit import UNIT
from joint_dates import SEEDS, evaluate, tensors
from joint_dates_data import normalized
from resource_opt import aggregate, require
from roll_bank import BODIES, Reissue, pinned, tasks


def load(root, lock, name, spec, scales):
    if spec[0] == "hx":
        tag = "scaled_table_"+name
        return old(root, lock[1], tag, ("scaled", "table", *spec), scales)
    path = root/"roll"/(name+".pt")
    require(digest(path) == lock[0]["models"][name]["table"], "new state")
    net = Reissue(spec, scales)
    net.load_state_dict(torch.load(path, map_location="cpu", weights_only=True), strict=True)
    return net.eval()


def models():
    yield from tasks()
    for risk, seed in product(("fixed", "forward"), SEEDS):
        yield f"hx_{risk}_{seed}", ("hx", risk, seed)


def locks():
    book = tuple(json.loads(Path(s+"-freeze.json").read_bytes()) for s in ("roll", "condition"))
    require(all(digest(k) == v for doc in book for k, v in doc["sources"].items())
            and book[0]["pinned"] == pinned(), "training")
    return book


def exchange(ids, v, scale, target, prior):
    w = np.repeat(weights(ids)/4., 4)

    def score(c, a):
        pred = np.concatenate([c[3], prior[:, None]], 1)
        y = actual(pred, target, a[4], scale)[0]
        return float(aggregate(y.ravel(), w, ETA)[0])

    rows = {}
    for body, risk, seed in product((*BODIES[1:], "hx"), ("fixed", "forward"), SEEDS):
        key = f"{body}_{risk}_{seed}"
        proposed = v[key]
        control = v[f"leak_{risk}_{seed}"]
        reference = v[f"hx_{risk}_{seed}"]
        ll, lr, rl, rr = (score(c, a) for c in (control, proposed) for a in (control, proposed))
        diff = compare(proposed[0], control[0], ids)
        require(abs(rr-ll-diff["delta"]) < 1.e-10, "content and paid share")
        rows[key] = dict(ll=ll, lr=lr, rl=rl, rr=rr, content=(rl-ll+rr-lr)*.5,
                         amount=(lr-ll+rr-rl)*.5, interaction=rr-lr-rl+ll, leak=diff,
                         hx=compare(proposed[0], reference[0], ids))
    return rows


def contrasts(records, ids):
    rows = {}
    for body, seed in product((*BODIES, "hx"), SEEDS):
        u = records[f"{body}_forward_{seed}"][0]
        v = records[f"{body}_fixed_{seed}"][0]
        rows[f"{body}_{seed}"] = compare(u, v, ids)
    return rows


def panel(root, stage, lock, stats, trace):
    data = raw(root, stage)
    n = len(data["ids"])
    merged, groups = {}, {}
    prior = np.full_like(data["y"], np.nan)
    visited = np.zeros(n, bool)
    for subset in ("ordinary", "script"):
        d = read(root, stage, subset)
        ix = d["ix"]
        require(not visited[ix].any() and np.array_equal(d["ids"], data["ids"][ix]), "join")
        visited[ix] = True
        prior[ix] = d["prior"]
        batch = tensors(subset, dict(x=normalized(data["x"][ix], stats),
                    p=np.concatenate([d["offers"][:, :, 0], d["prior"][:, None]], 1), y=d["y"]))
        law = Process(d)
        rows = {}
        for key, spec in models():
            net = load(root, lock, key, spec, d["scale"])
            start = time.perf_counter()
            y, loss, cost, _, a, content, _ = evaluate(net, batch)
            elapsed = time.perf_counter()-start
            pred = np.concatenate([content, d["prior"][:, None]], 1)
            yy, ll, cc = actual(pred, d["y"], a, d["scale"])
            error = float(max(abs(y-yy).max(), abs(ll-loss).max(), abs(cost-cc).max()))
            if key in ("hx_forward_6101", "leak_forward_6101"):
                i = int(key.startswith("hx"))
                error = max(error, float(abs(a-d["shadow"][:, :, i]).max()),
                            float(abs(content-d["offers"][:, :, i+1]).max()))
            require(error < 1.e-10, "independent evaluator")
            rows[key] = dict(**summarize(d["ids"], y, loss, cost, d["scale"], law),
                             seconds=elapsed, error=error)
            values = y, loss, cost, content, a
            if key not in merged:
                merged[key] = [np.full((n, *r.shape[1:]), np.nan) for r in values]
            for dest, v in zip(merged[key], values, strict=True):
                dest[ix] = v
        groups[subset] = dict(models=rows, rows=len(ix))
    require(visited.all() and all(np.isfinite(r).all() for a in merged.values() for r in a), "records")
    all_rows = {}
    for name, _ in models():
        record = merged[name]
        all_rows[name] = summarize(data["ids"], *record[:3], d["scale"])
        np.floor(record[4]*UNIT).astype("<u4").tofile(trace)
    groups["all"] = dict(models=all_rows, rows=n, actors=len(np.unique(data["ids"])),
                         exchange=exchange(data["ids"], merged, d["scale"], data["y"], prior),
                         risk=contrasts(merged, data["ids"]))
    return groups


def run(root):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    lock = locks()
    src = root/"joint-dates"/"stats.npy"
    require(digest(src) == json.loads(Path("joint-dates-data.json").read_bytes())["stats"], "input")
    stats = np.load(src, allow_pickle=False)
    file = root/"roll"/"booked.dat"
    with file.open("wb") as trace:
        panels = {stage: panel(root, stage, lock, stats, trace) for stage in ("cal", "outer")}
    return dict(panels=panels, trace=digest(file), sources={k: digest(k) for k in (
        "roll-freeze.json", "condition-freeze.json", "roll_eval.py", "bank-cal-data.json",
        "bank-outer-data.json", "dates_eval.py", "bank_eval.py", "bank_data.py", "joint_dates_data.py")})


if __name__ == "__main__":
    os.umask(0o077)
    result = run(Path(os.environ["AV_CACHE"]))
    dump(Path("roll-results.json"), result)
    for name, panel in result["panels"].items():
        for body in (*BODIES, "hx"):
            print(name, body, [round(np.mean([panel["all"]["models"][f"{body}_{risk}_{seed}"]["ce"]
                               for seed in SEEDS]), 7) for risk in ("fixed", "forward")])
