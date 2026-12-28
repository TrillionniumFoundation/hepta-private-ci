"""Train the content, HCSN drive, ledger feedback and commitment jointly on 56 people."""
import argparse
import json
import os
from pathlib import Path
import time

import torch
from audience_allocate import tables
from audience_bank import environment, load
from audience_network import backward, batch, calibrate, evaluate, network, tasks
from audience_utility import evaluate as actual
from av_data import digest, dump
from dates_opt import Process
from resource_opt import require
from roll_bank import pinned


def sources():
    return {k: digest(k) for k in ("AUDIENCE_FIT.md", "audience-train-bank.json",
        "audience-allocation.json", "audience_allocate.py", "audience_network.py", "audience_utility.py",
        "audience_bank.py", "dates_opt.py", "audience_fit.py", "roll_bank.py", "conditional_roll.py",
        "condition.py", "joint_dates.py", "test_audience.py")}


def fit(root, key, spec, d, law, inputs, schedule):
    file = root/"audience"/(key+".pt")
    if file.with_suffix(".json").exists():
        check(root, key)
        return
    start = time.perf_counter()
    model = network(spec, d["scale"], schedule)
    stats = calibrate(model, inputs, law.w)
    initial = {k: v.detach().clone() for k, v in model.named_parameters()}
    opt = torch.optim.Adam(model.parameters(), lr=.003, foreach=False)
    snapshots, grads, replay = {}, [], 0.
    for step in range(49):
        opt.zero_grad(set_to_none=True)
        values, out, a, *_ = evaluate(model, inputs)
        value, marginal = law.value(values, spec[1])
        if step in (0, 16, 48):
            ref, _, cost, metrics = actual(d["y"], out, a, d["scale"])
            error = float(abs(values-ref).max())
            require(error < 1.e-10, "physical and audience")
            snapshots[str(step)] = dict(value=value, ce=law.value(ref, "fixed")[0],
                forward=law.value(ref, "forward")[0], cost=(law.w @ cost).tolist(),
                exact=(law.w @ metrics["exact"]).tolist(), error=error,
                updated={k: int((v != initial[k]).sum()) for k, v in model.named_parameters()})
        if step == 48:
            break
        replay = max(replay, backward(model, inputs, values, marginal))
        require(all(v.grad is not None for v in model.parameters()), "connected graph")
        grads.append(float(torch.nn.utils.clip_grad_norm_(model.parameters(), 1., error_if_nonfinite=True)))
        opt.step()
    torch.save(model.state_dict(), file)
    row = dict(key=key, sources=sources(), pinned=pinned(), weights=digest(file), snapshots=snapshots,
               gradients=grads, stats=stats, replay=replay, seconds=time.perf_counter()-start,
               parameters=sum(p.numel() for p in model.parameters()))
    dump(file.with_suffix(".json"), row)
    print(key, *(round(s["value"], 7) for s in snapshots.values()), round(row["seconds"], 2), flush=True)


def check(root, key):
    file = root/"audience"/(key+".pt")
    r = json.loads(file.with_suffix(".json").read_bytes())
    require(r.pop("key") == key and r.pop("pinned") == pinned() and r.pop("sources") == sources()
            and r["weights"] == digest(file) and r["parameters"] == 8450, "frozen graph")
    return r


def worker(root, lane):
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    if lane:
        first, stride = lane
        require(0 <= first < stride, "partition")
        d = load(root, "train")
        law = Process(environment(d))
        inputs = batch(d)
        anchor = tables(root)["lookup_neutral_single"]
        for key, spec in list(tasks())[first::stride]:
            fit(root, key, spec, d, law, inputs, anchor)
    else:
        rows = {key: check(root, key) for key, _ in tasks()}
        dump(Path("audience-freeze.json"), dict(models=rows, sources=sources(),
                                                pinned=pinned(), torch=torch.__version__))
        print(len(rows), max(r["replay"] for r in rows.values()))


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker", type=int, nargs=2)
    worker(Path(os.environ["AV_CACHE"]), parser.parse_args().worker)
