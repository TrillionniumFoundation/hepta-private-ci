"""Build shadow proposal trajectories and controller signals on disjoint recordings."""
import json
import os
from pathlib import Path
import sys
import time
import numpy as np
import torch
from av_data import digest, dump, identity, load, weights, projection
from av_stage import check
from condition import tasks
from condition_eval import load as model
from dates_data import build, flow, predict
from joint_dates import evaluate, tensors
from joint_dates_data import normalized
from novel_train import unfamiliar
from resource_opt import require

GROUP = "RLH"
NETS = ("scaled_table_leak_forward_6101", "scaled_table_hx_forward_6101")


def raw(root, stage):
    lock = json.loads(Path("bank-"+stage+".json").read_bytes())
    with np.load(root/"bank"/(stage+".npz"), allow_pickle=False) as f:
        d = dict(f)
    require(identity(d) == lock["data"] and lock["code"] == digest("bank_source.py")
            and lock["protocol"] == digest("PORTFOLIO_BANK.md"), "panel")
    return d


def select(d, group):
    return d["offers"][:, :, [GROUP.index(s) for s in group]]


def prepare(root, stage):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    frozen = json.loads(Path("condition-freeze.json").read_bytes())
    rules = json.loads(Path("dates-data.json").read_bytes())
    meta = json.loads(Path("joint-dates-data.json").read_bytes())
    statsfile = root/"joint-dates"/"stats.npy"
    require(all(digest(k) == v for k, v in frozen["sources"].items()) and frozen["hx"] == check(root/"hx")
            and digest(statsfile) == meta["stats"], "trained only")
    stats = np.load(statsfile, allow_pickle=False)
    scale = np.asarray(meta["scale"])
    d = raw(root, stage)
    actors, x, y = load(root, 0)
    if stage == "outer":
        previous = raw(root, "cal")
        require(set(previous["ids"]).isdisjoint(d["ids"]), "actor exclusion")
    require(set(d["ids"]).isdisjoint(actors) and np.array_equal(unfamiliar(d["x"], x), d["novel"]),
            "support")
    out = {}
    for subset in ("ordinary", "script"):
        ix = np.flatnonzero(d["novel"] == (subset == "script"))
        ids, z, target = (d[k][ix] for k in ("ids", "x", "y"))
        start = time.perf_counter()
        _, proposals = predict((None, actors, x, y, z))
        seconds = dict(R=time.perf_counter()-start)
        data = dict(x=normalized(z, stats), p=proposals, y=target)
        batch = tensors(subset, data)
        paths, _ = flow(projection(x, weights(actors))(z))
        rule = root/"dates"/(subset+".json")
        require(digest(rule) == rules["sets"][subset]["rule"], "signals")
        env, _ = build(proposals, target, ids, paths, scale, json.loads(rule.read_bytes()))
        offers, paid = [proposals[:, :4]], []
        for name, key in zip(GROUP[1:], NETS, strict=True):
            net = model(root, frozen, key, dict(tasks())[key], scale)
            start = time.perf_counter()
            _, _, _, _, a, v, _ = evaluate(net, batch)
            seconds[name] = time.perf_counter()-start
            paid.append(a)
            offers.append(v)
        archive = dict(**env, ix=ix, prior=proposals[:, 4], y=target, offers=np.stack(offers, 2),
                       shadow=np.stack(paid, 2), scale=scale)
        np.savez(root/"bank"/(stage+"-"+subset+".npz"), **archive)
        out[subset] = dict(rows=len(ids), actors=len(np.unique(ids)), data=identity(archive),
                           seconds=seconds, per_node=np.bincount(env["dist"][:, -1], minlength=16).tolist())
    return dict(panel=digest("bank-"+stage+".json"), stage=stage, sets=out,
                sources={k: digest(k) for k in ("bank_data.py", "condition-freeze.json",
                                                "condition_eval.py", "dates-data.json", "av-prefix.json")})


def read(root, stage, subset):
    ref = json.loads(Path("bank-"+stage+"-data.json").read_bytes())
    with np.load(root/"bank"/(stage+"-"+subset+".npz"), allow_pickle=False) as f:
        archive = dict(f)
    require(identity(archive) == ref["sets"][subset]["data"]
            and all(digest(k) == v for k, v in ref["sources"].items())
            and ref["panel"] == digest("bank-"+stage+".json"), "source")
    return archive


if __name__ == "__main__":
    os.umask(0o077)
    stage = sys.argv[1]
    require(stage in ("cal", "outer"), "stage")
    print(dump(Path("bank-"+stage+"-data.json"), prepare(Path(os.environ["AV_CACHE"]), stage)))
