"""A full factorial transfer test with crossed proposals and holdings from shadow paths."""
import json
import os
from pathlib import Path
import time
import numpy as np
import torch
from av_data import digest, dump
from av_opt import ETA
from av_stage import check
from condition import Controlled, tasks
from dates_eval import PANELS, actual, compare
from dates_opt import Process
from joint_dates import SEEDS, evaluate, tensors
from joint_dates_data import testing
from joint_dates_eval import score
from resource_opt import aggregate, require


def load(root, frozen, key, spec, scale):
    path = root/"condition"/(key+".pt")
    require(digest(path) == frozen["models"][key]["table"], "frozen weights")
    net = Controlled(spec, scale)
    net.load_state_dict(torch.load(path, map_location="cpu", weights_only=True), strict=True)
    return net.eval()


def swap(law, scale, batch, raw):
    def one(content, amount):
        decoded, _ = raw[content]
        _, a = raw[amount]
        p = np.concatenate([decoded, batch[1][:, 4:].numpy()], 1)
        y, loss, used = actual(p, batch[3].numpy(), a, scale)
        return dict(ce=law.value(y, "fixed")[0], forward=law.value(y, "forward")[0],
                    loss=(law.w @ loss.mean(1)).tolist(), use=(law.w @ used).tolist())
    tags = ("leak", "hx")
    grid = {c+"_"+a: one(c, a) for c in tags for a in tags}
    delta = {}
    for m in ("ce", "forward"):
        aa, ab, ba, bb = (grid[c+"_"+a][m] for c in tags for a in tags)
        delta[m] = dict(content=(ba-aa+bb-ab)/2., amount=(ab-aa+bb-ba)/2.,
                        interaction=bb-ba-ab+aa, total=bb-aa)
    return dict(grid=grid, delta=delta)


def effects(data, values):
    out = {}
    for seed in SEEDS:
        def get(x):
            return values[f"{x}_{seed}"]
        rows = {}
        for body in ("hx", "leak"):
            for risk in ("fixed", "forward"):
                name = body+"_"+risk
                r, t, s, b = (get(k+"_"+name) for k in ("raw_flat", "raw_table",
                                                          "scaled_flat", "scaled_table"))
                rows[name] = dict(scale=compare(s, r, data["ids"]), start=compare(b, s, data["ids"]),
                                  table=compare(t, r, data["ids"]), both=compare(b, r, data["ids"]))
        a, b, c, d = (get(f"scaled_table_{body}_{risk}") for body in ("leak", "hx")
                      for risk in ("fixed", "forward"))
        pairs = [(b, a), (d, c), (d, b), (c, a)]
        z = {k: compare(u, v, data["ids"]) for k, (u, v) in
             zip(("B-A", "D-C", "D-B", "C-A"), pairs, strict=True)}
        z["interaction"] = z["D-C"]["delta"]-z["B-A"]["delta"]
        out[seed] = dict(contrasts=rows, factorial=z)
    return out


def panel(root, name, meta, frozen, old):
    subset, data, samples = testing(root, name, meta)
    batch = tensors(subset, samples)
    law = Process(data)
    records, values, traces, bank = {}, {}, [], {s: {} for s in SEEDS}
    for key, spec in tasks():
        net = load(root, frozen, key, spec, meta["scale"])
        start = time.perf_counter()
        row, y, a, trace = score(law, net, batch)
        row["seconds"] = time.perf_counter()-start
        if subset == "script":
            require(not a[:, :, 0].any(), "unsupported text")
        if spec[:2] == ("scaled", "table") and spec[3] == "forward":
            offer = evaluate(net, batch)[5]
            bank[spec[-1]][spec[2]] = (offer, a)
        traces.append(trace)
        records[key] = row
        values[key] = y
    crossed = {s: swap(law, np.array(meta["scale"]), batch, bank[s]) for s in SEEDS}
    for seed, z in crossed.items():
        for b in ("hx", "leak"):
            row = z["grid"][b+"_"+b]
            other = records[f"scaled_table_{b}_forward_{seed}"]
            require(max(abs(row[k]-other[k]) for k in ("ce", "forward")) < 1.e-10, "own branch")
    means = {}
    for k in records:
        group = k.rsplit("_", 1)[0]
        if group in means:
            continue
        rr = [records[f"{group}_{s}"] for s in SEEDS]
        means[group] = {m: np.mean([r[m] for r in rr], 0).tolist()
                        for m in ("ce", "forward", "losses", "worst", "cost", "stages")}
    return dict(n=len(data["ids"]), subset=subset, models=records, means=means, crossed=crossed,
                differences=effects(data, values), tables=old["groups"][name]["tables"]), np.concatenate(traces)


def run(root):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    frozen = json.loads(Path("condition-freeze.json").read_bytes())
    meta = json.loads(Path("joint-dates-data.json").read_bytes())
    old = json.loads(Path("joint-dates-results.json").read_bytes())
    require(check(root/"hx") == frozen["hx"] and
            all(digest(k) == v for k, v in frozen["sources"].items()), "bindings")
    groups, traces = {}, []
    for name in PANELS:
        group, t = panel(root, name, meta, frozen, old)
        traces.append(t)
        groups[name] = group
        print(name, group["means"]["scaled_table_hx_forward"]["ce"], flush=True)
    path = root/"condition"/"offline.dat"
    trace = np.concatenate(traces)
    trace.tofile(path)
    return dict(groups=groups, code=digest(__file__), rows=len(trace), trace=digest(path),
                training=digest("condition-freeze.json"), original=digest("joint-dates-results.json"),
                score=digest("joint_dates_eval.py"))


if __name__ == "__main__":
    os.umask(0o077)
    dump(Path("condition-results.json"), run(Path(os.environ["AV_CACHE"])))
