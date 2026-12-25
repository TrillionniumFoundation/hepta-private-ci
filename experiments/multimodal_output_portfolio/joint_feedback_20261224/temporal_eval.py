"""Common paired evaluator for alternative recurrent readouts and independent early settlement."""
import json
from pathlib import Path
import time

import numpy as np
import torch
from av_data import digest, weights
from av_opt import ETA
from bank_data import raw, read
from bank_eval import summarize
from dates_eval import actual, compare
from dates_opt import Process
from debit import UNIT
from joint_dates import tensors, SEEDS, evaluate
from joint_dates_check import replay, scores
from joint_dates_data import normalized
from joint_dates_live import Stream
from native_debit import bind, ELF
from resource_opt import aggregate, require
from roll_bank import pinned
from roll_eval import locks as previous, load as original


def verified(name):
    data = json.loads(Path(name+".json").read_bytes())
    require(all(digest(k) == v for k, v in data["sources"].items()), name)
    return data


def network(root, folder, frozen, make, key, scale):
    file = root/folder/(key+".pt")
    require(frozen["pinned"] == pinned() and digest(file) == frozen["models"][key]["table"], "network")
    body, risk, seed = key.split("_")
    proposal = make((body, risk, int(seed)), scale)
    proposal.load_state_dict(torch.load(file, map_location="cpu", weights_only=True), strict=True)
    return proposal.eval()


def inputs(root, stage):
    raw_data = raw(root, stage)
    n = len(raw_data["ids"])
    file = root/"joint-dates"/"stats.npy"
    meta = json.loads(Path("joint-dates-data.json").read_bytes())
    require(digest(file) == meta["stats"], "input normalization")
    stats = np.load(file, allow_pickle=False)
    used = np.zeros(n, bool)
    prior = np.empty_like(raw_data["y"])
    groups = {}
    for subset in ("ordinary", "script"):
        d = read(root, stage, subset)
        ix = d["ix"]
        require(not used[ix].any() and np.array_equal(raw_data["ids"][ix], d["ids"]), "join")
        used[ix] = True
        prior[ix] = d["prior"]
        batch = tensors(subset, dict(x=normalized(raw_data["x"][ix], stats),
                    p=np.concatenate([d["offers"][:, :, 0], d["prior"][:, None]], 1), y=d["y"]))
        groups[subset] = ix, Process(d), batch
    require(used.all(), "all inputs")
    return raw_data, prior, groups, np.array(meta["scale"])


def exchange(v, base, ids, score):
    aa, ab, ba, bb = [score(c[3], a[4]) for c in (base, v) for a in (base, v)]
    direct = compare(v[0], base[0], ids)
    require(abs(direct["delta"]-bb+aa) < 1.e-10, "paired exchange")
    return dict(**direct, aa=aa, ab=ab, ba=ba, bb=bb, content=(ba-aa+bb-ab)*.5,
                amount=(ab-aa+bb-ba)*.5, interaction=bb-ab-ba+aa)


def panel(root, folder, stage, make, frozen, pairs, trace):
    raw_data, prior, groups, scale = inputs(root, stage)
    ids, y = raw_data["ids"], raw_data["y"]
    n = len(ids)
    w = np.repeat(weights(ids)/4., 4)
    def score(content, strength):
        v = actual(np.concatenate([content, prior[:, None]], 1), y, strength, scale)[0]
        return float(aggregate(v.ravel(), w, ETA)[0])
    previous_lock = previous()
    old = verified("roll-results")["panels"][stage]["all"]
    records, matrix = {}, {}
    for risk in ("fixed", "forward"):
        for seed in SEEDS:
            values = {}
            for body in dict.fromkeys(n for pair in pairs for n in pair):
                key = f"{body}_{risk}_{seed}"
                fresh = key in frozen["models"]
                if fresh:
                    model = network(root, folder, frozen, make, key, scale)
                else:
                    model = original(root, previous_lock, key, (body, risk, seed), scale)
                start = time.perf_counter()
                split = {}
                for group, (ix, law, batch) in groups.items():
                    z, loss, cost, _, a, offer, _ = evaluate(model, batch)
                    if group == "ordinary":
                        saved = [np.empty((n, *r.shape[1:])) for r in (z, loss, cost, offer, a)]
                    for dest, part in zip(saved, (z, loss, cost, offer, a), strict=True):
                        dest[ix] = part
                    split[group] = dict(ce=law.value(z, "fixed")[0], forward=law.value(z, "forward")[0])
                elapsed = time.perf_counter()-start
                v = values[body] = saved
                record = summarize(ids, *v[:3], scale)
                if fresh:
                    with (root/folder/(key+"-"+stage+".u32")).open("wb") as f:
                        np.floor(v[4]*UNIT).astype("<u4").tofile(f)
                    trace[key] = digest(root/folder/(key+"-"+stage+".u32"))
                    records[key] = dict(**record, seconds=elapsed, groups=split)
                else:
                    require(abs(record["ce"]-old["models"][key]["ce"]) < 1.e-10, "retained control")
            for a, b in pairs:
                key = f"{a}_{b}_{risk}_{seed}"
                matrix[key] = exchange(values[a], values[b], ids, score)
    require(records.keys() == frozen["models"].keys(), "all networks")
    return dict(models=records, pairs=matrix, rows=n, actors=len(np.unique(ids)))


def controls(root, folder, make, pairs, sources):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    frozen = verified(folder+"-freeze")
    trace = dict(cal={}, outer={})
    rows = {s: panel(root, folder, s, make, frozen, pairs, trace[s]) for s in trace}
    return dict(panels=rows, trace=trace, sources={k: digest(k) for k in (
        "temporal_eval.py", folder+"-freeze.json", "roll-results.json", "roll_eval.py",
        "bank-cal-data.json", "bank-outer-data.json", "bank_eval.py", "bank_data.py", *sources)})


def deliver(root, folder, make, image):
    reference = verified(folder+"-results")
    frozen = verified(folder+"-freeze")
    pay = bind(image)
    count = 0
    def debit(*args):
        nonlocal count
        count += 1
        return pay(*args)
    engine = Stream(root, debit)
    scale = np.array(engine.meta["scale"])
    rows = {}
    size = 0
    for stage in ("cal", "outer"):
        data = raw(root, stage)
        w, x = weights(data["ids"]), data["x"]
        n = len(x)
        results = rows[stage] = {}
        for key in frozen["models"]:
            file = root/folder/(key+"-"+stage+".u32")
            require(digest(file) == reference["trace"][stage][key], "offline allocation")
            expected = np.fromfile(file, dtype="<u4").reshape(n, 4, 4)
            net = network(root, folder, frozen, make, key, scale)
            start = time.perf_counter()
            paths = [replay(engine, net, x[i:i+96], 3) for i in range(0, n, 96)]
            elapsed = time.perf_counter()-start
            full, paid = [np.concatenate(items) for items in zip(*paths)]
            diff = abs(expected.astype(np.int64)-paid[:, :, :4])
            require(not diff[:, 0].any() and not paid[data["novel"], :, 0].any(), "first date")
            for end in range(3):
                for i in range(0, n, 73):
                    a, b = replay(engine, net, x[i:i+73], end)
                    require(np.array_equal(b, paid[i:i+73, :end+1]) and
                            abs(a-full[i:i+73, :end+1]).max() < 1.e-10, "causal")
            value = scores(full, paid, data["y"], scale)
            ce = aggregate(value.ravel(), np.repeat(w/4., 4), ETA)[0]
            by_date = [aggregate(col, w, ETA)[0] for col in value.T]
            old = reference["panels"][stage]["models"][key]
            results[key] = dict(seconds=elapsed, ce=ce, delta=ce-old["ce"], date=by_date,
                                max_stage=float(abs(np.array(by_date)-old["stages"]).max()),
                                moved=int((diff > 0).any((1, 2)).sum()), units=int(diff.max()))
            size += n
            if len(results) % 6 == 0:
                print(stage, len(results), count, flush=True)
    require(count == 40*size, "all payments")
    return dict(panels=rows, rows=size, stops=4*size, calls=count, elf=ELF,
                sources={k: digest(k) for k in ("temporal_eval.py", folder+"-results.json",
                "joint_dates_check.py", "joint_dates_live.py", "native_debit.py")})
