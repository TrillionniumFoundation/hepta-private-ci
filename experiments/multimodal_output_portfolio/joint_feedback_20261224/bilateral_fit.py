"""Run one common 48-update experiment across matched initialization, risk, exposure and body."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import time
import numpy as np
import torch

from audience_allocate import tables
from audience_bank import load
from audience_data import read
from audience_network import batch, evaluate, calibrate
from audience_transport import Coupling
from av_data import digest, dump, weights
from bilateral import model, tasks, profile
from bilateral_price import Objective, replay
from resource_opt import require
from roll_bank import pinned


def sources():
    return {k: digest(k) for k in ("BILATERAL.md", "bilateral.py", "bilateral_fit.py", "bilateral_price.py",
            "test_bilateral.py", "clock_game.py", "nested_game.py", "exit_tree.py",
            "audience_network.py", "audience-train-bank.json", "audience-allocation.json",
            "audience_transport.py", "conditional_roll.py", "roll_bank.py")}


def check(root, key):
    file = root/"bilateral"/(key+".pt")
    r = json.loads(file.with_suffix(".json").read_bytes())
    require(r.pop("key") == key and r.pop("pinned") == pinned() and r.pop("sources") == sources()
            and r["weights"] == digest(file) and r["parameters"] == 8450, "training cache")
    return r


def fit(root, key, spec, d, inputs, objective, schedule):
    file = root/"bilateral"/(key+".pt")
    if file.with_suffix(".json").exists():
        check(root, key)
        return
    started = time.perf_counter()
    cpu = time.process_time()
    net = model(spec, d["scale"], schedule)
    stats = calibrate(net, inputs, objective.law.w)
    init = {k: p.detach().clone() for k, p in net.named_parameters()}
    initial = sha256(b"".join(z.numpy().tobytes() for z in init.values())).hexdigest()
    opt = torch.optim.Adam(net.parameters(), lr=.003, foreach=False)
    metrics, history = {}, []
    err = 0.
    for i in range(49):
        opt.zero_grad(set_to_none=True)
        _, x, a, *_ = evaluate(net, inputs)
        row, adj = objective.adjoint(x, a, spec[2] == "joint")
        entry = [row["ce"], row["choice"]]
        if i in (0, 16, 48):
            metrics[str(i)] = dict(**row, changed={k: int((p != init[k]).sum())
                                                   for k, p in net.named_parameters()})
        if i == 48:
            break
        err = max(err, replay(net, inputs, adj, (x, a)))
        require(all(p.grad is not None for p in net.parameters()), "disconnected weights")
        norm = float(torch.nn.utils.clip_grad_norm_(net.parameters(), 1., error_if_nonfinite=True))
        history.append([*entry, norm])
        opt.step()
    require(all(k > 0 for k in metrics["48"]["changed"].values()), "all weight groups changed")
    torch.save(net.state_dict(), file)
    result = dict(key=key, stats=stats, metrics=metrics, trace=history, sources=sources(), pinned=pinned(),
                  parameters=sum(v.numel() for v in net.parameters()), profile=profile(spec[0]),
                  initial=initial, weights=digest(file), error=err, seconds=time.perf_counter()-started,
                  cpu_seconds=time.process_time()-cpu)
    dump(file.with_suffix(".json"), result)
    print(key, *(round(m["ce"], 7) for m in metrics.values()), round(result["seconds"], 2), flush=True)


def worker(root, lane):
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    (root/"bilateral").mkdir(mode=0o700, exist_ok=True)
    if lane:
        start, stride = lane
        require(0 <= start < stride, "worker")
        d = load(root, "train")
        train = read(root, "train")
        require(np.array_equal(d["ids"], train["ids"]), "training identities")
        inputs = batch(d)
        law = Coupling(train["votes"], weights(train["ids"]))
        opt = {k: Objective(law, d["dist"], d["ids"], d["y"], d["scale"], k == "adaptive")
               for k in ("fixed", "adaptive")}
        schedule = tables(root)["lookup_neutral_single"]
        print("training", len(law.w), len(law.index), start, stride, flush=True)
        for key, spec in list(tasks())[start::stride]:
            fit(root, key, spec, d, inputs, opt[spec[1]], schedule)
    else:
        rows = {k: check(root, k) for k, _ in tasks()}
        for s in (6101, 6102, 6103):
            require(len({r["initial"] for k, r in rows.items() if k.endswith(str(s))}) == 1, "seed")
        dump(Path("bilateral-freeze.json"), dict(models=rows, sources=sources(),
                                               pinned=pinned(), torch=torch.__version__))
        print(len(rows), max(r["error"] for r in rows.values()))


if __name__ == "__main__":
    os.umask(0o077)
    args = argparse.ArgumentParser()
    args.add_argument("--worker", nargs=2, type=int)
    worker(Path(os.environ["AV_CACHE"]), args.parse_args().worker)
