"""Evaluate frozen networks, decode on each date and replay the exposure interventions."""
import json
import os
from pathlib import Path
import numpy as np
import torch

from av_data import digest, dump
from av_opt import ETA
from av_stage import check
from dates_data import TIMES
from dates_eval import compare, PANELS, actual
from dates_opt import Process, FEES
from debit import UNIT
from joint_dates import Generator, SEEDS, evaluate, tasks, tensors
from joint_dates_data import testing
from resource_opt import C, aggregate, require


def score(law, net, batch, **options):
    y, loss, cost, output, a, proposal, _ = evaluate(net, batch, **options)
    pred = np.concatenate([proposal, batch[1][:, 4:].numpy()], 1)
    scale = net.scales.numpy()
    direct, check_loss, used = actual(pred, batch[3].numpy(), a, scale)
    error = max(abs(check_loss-loss).max(), abs(direct-y).max(), abs(used-cost).max())
    require(error < 1.e-10, "vectors")
    units = np.floor(a*UNIT).astype(np.int64)
    approx = actual(pred, batch[3].numpy(), units/UNIT, scale)[0]
    left = 16*UNIT - np.cumsum(units @ C.astype(int), 1) - (FEES*UNIT).astype(int)
    require(left.min() >= 0 and units.sum(1).max() <= UNIT, "integer")
    trace = np.concatenate([units, left[:, :, None]], 2).astype("<u4")
    w = law.w
    row = dict(ce=law.value(y, "fixed")[0], forward=law.value(y, "forward")[0],
               mean=law.value(y, "neutral")[0], cost=(w @ cost).tolist(),
               stages=[aggregate(v, w, ETA)[0] for v in y.T], peak=(cost+FEES).max(),
               losses=(w @ loss.mean(1)).tolist(), worst=w @ (1.-loss/scale).min(2).mean(1),
               rounding=abs(approx-y).max(), error=error)
    return row, y, a, trace


def effects(data, controls):
    results = {}
    for kind in ("prior", "ridge"):
        by_seed = {}
        for seed in SEEDS:
            a, b, c, d = (controls[f"{body}_{risk}_{kind}_{seed}"] for body in ("leak", "hx")
                          for risk in ("fixed", "forward"))
            pairs = [(b, a), (d, c), (d, b), (c, a)]
            result = {k: compare(u, v, data["ids"]) for k, (u, v) in
                      zip(("B-A", "D-C", "D-B", "C-A"), pairs, strict=True)}
            result["interaction"] = result["D-C"]["delta"]-result["B-A"]["delta"]
            by_seed[seed] = result
        results[kind] = by_seed
    return results


def panel(root, name, meta, seal):
    subset, data, obs = testing(root, name, meta)
    inputs = tensors(subset, obs)
    tree = Process(data)
    records, control, logs = {}, {}, []
    for key, spec in tasks():
        file = root/"joint-dates"/(key+".pt")
        require(digest(file) == seal["models"][key]["history"]["16"]["table"], "weight")
        net = Generator(spec, meta["scale"])
        net.load_state_dict(torch.load(file, map_location="cpu", weights_only=True), strict=True)
        net.eval()
        row, y, a, trace = score(tree, net, inputs)
        logs.append(trace)
        if subset == "script":
            require(not a[:, :, 0].any(), "protection")
        control[key] = y
        if spec[:3] == ("hx", "forward", "ridge"):
            for effect, flags in (("disconnect", dict(inject=False)), ("baseline", dict(adjust=False))):
                alt, z, b, _ = score(tree, net, inputs, **flags)
                row[effect] = dict(record=alt, amount_change=abs(a-b).max(),
                                   first_change=abs(a[:, 0]-b[:, 0]).max(),
                                   contrast=compare(y, z, data["ids"]))
        records[key] = row
    anchors = json.loads(Path("dates-results.json").read_bytes())["panels"][name]["policies"]
    differences = effects(data, control)
    means = {}
    for k, spec in tasks():
        title = "_".join(spec[:3])
        if title in means:
            continue
        replicas = [records[f"{title}_{i}"] for i in SEEDS]
        means[title] = {field: float(np.mean([r[field] for r in replicas]))
                        for field in ("ce", "forward", "worst")}
        means[title]["losses"] = np.mean([r["losses"] for r in replicas], 0).tolist()
    return dict(rows=len(data["ids"]), actors=len(np.unique(data["ids"])), models=records,
                effects=differences, means=means, subset=subset,
                tables={k: anchors[k]["values"]["fixed"]
                        for k in ("forward_dist_preset", "forward_dist_feedback",
                                  "forward_single", "forward_hx_feedback")}), np.concatenate(logs)


def evaluate_all(root):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    seal = json.loads(Path("joint-dates-freeze.json").read_bytes())
    meta = json.loads(Path("joint-dates-data.json").read_bytes())
    require(check(root/"hx") == seal["hx"] and
            all(digest(k) == v for k, v in seal["sources"].items()), "training")
    groups = {}
    paths = []
    for k in PANELS:
        result, traces = panel(root, k, meta, seal)
        groups[k] = result
        paths.append(traces)
        print(k, result["means"]["hx_forward_ridge"]["ce"], flush=True)
    dest = root/"joint-dates"/"offline.dat"
    log = np.concatenate(paths)
    log.tofile(dest)
    return dict(groups=groups, code=digest(__file__), plans=len(log), trace=digest(dest),
                training=digest("joint-dates-freeze.json"), prior=digest("dates-results.json"))


if __name__ == "__main__":
    os.umask(0o077)
    dump(Path("joint-dates-results.json"), evaluate_all(Path(os.environ["AV_CACHE"])))
