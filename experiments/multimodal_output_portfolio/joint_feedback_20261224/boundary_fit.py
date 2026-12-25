"""Matched joint output training with an intervening price message layer."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from itertools import product
import os
from pathlib import Path
import multiprocessing as mp
import time

import torch
from av_data import dump, digest
from boundary_model import fast, CODES, network, installed
from exchange import RISKS, value, prepare, Program
from exchange_fit import STEPS, BATCH, SEEDS, weights, saved
from resource_opt import require
from syntax_data import draws, load
from verify_ewt import read


def tasks():
    for seed, risk, code in product(SEEDS, RISKS, CODES):
        yield f"{code}_{risk}_{seed}", (code, risk, seed)


def sources():
    return {k: digest(k) for k in ("BOUNDARY.md", "boundary_model.py", "boundary_fit.py", "test_boundary.py",
       "exchange.py", "exchange_fit.py", "exchange-fits.json", "syntax_model.py", "syntax_data.py",
       "spoken-train-panel.json")}


def learn(model, ix, risk, steps):
    orders, other = [], []
    for key, p in model.named_parameters():
        (orders if key in ("terminal", "calendar", "feedback.weight") else other).append(p)
    optimizer = torch.optim.AdamW([{"params": other, "lr": .002}, {"params": orders, "lr": .006}])
    trace = []
    for j, row in enumerate(torch.from_numpy(ix[:steps]).unbind(), 1):
        batch = {k: v.index_select(0, row) for k, v in PANEL.items()}
        optimizer.zero_grad(set_to_none=True)
        obj, y, loss, order = value(model, batch, "exchange", risk)
        criterion = obj.mean()
        criterion.backward()
        norm = torch.nn.utils.clip_grad_norm_(model.parameters(), 1., error_if_nonfinite=True)
        if j in (1, 32, 128, 512, 1024, STEPS):
            trace.append(dict(step=j, objective=criterion.item(), grad=norm.item(), reward=y.detach().mean().item(),
                         price=order.detach().sum(1).mean(0).tolist(), losses=loss.detach().mean((0, 1)).tolist()))
        optimizer.step()
    require(all(p.grad is not None and torch.isfinite(p.grad).all() for p in model.parameters()), "gradients")
    return trace


def fit(job):
    name, (code, risk, seed) = job
    ref = BASE["fits"][f"leak_exchange_{risk}_{seed}"]
    ix = draws(IDS, seed, STEPS, BATCH)
    schedule = sha256(ix.tobytes()).hexdigest()
    require(schedule == ref["indices"], "draws")
    start = time.monotonic()
    cpu = time.process_time()
    model = network(code, seed, BASE)
    init = weights(model)
    require(init == ref["initial"] and sum(p.numel() for p in model.parameters()) == ref["n"], "paired")
    log = learn(model, ix, risk, STEPS)
    spent = time.process_time()-cpu
    elapsed = time.monotonic()-start
    final = weights(model)
    require(final != init, "updated")
    file = ROOT/"boundary"/(name+".pt")
    torch.save(model.state_dict(), file)
    row = dict(n=ref["n"], initial=init, final=final, indices=schedule, trace=log, file=digest(file),
               cpu=spent, seconds=elapsed)
    print(name, log[-1]["objective"], spent, elapsed, flush=True)
    return name, row


def train(root):
    global ROOT, IDS, PANEL, BASE
    torch.set_num_threads(1)
    operator, stamp = installed(), sources()
    fast.binary()
    fast.constants()
    d = load(root, "train")
    BASE, ROOT = saved(), root
    PANEL, IDS = prepare(d, BASE["design"]), d["ids"]
    (root/"boundary").mkdir(exist_ok=True)
    # Exact replay of the prior procedure on a fresh affine model before adding the intervention.
    replay = {}
    for risk in RISKS:
        model = Program("leak", SEEDS[0], BASE["stats"], BASE["design"])
        old = BASE["fits"][f"leak_exchange_{risk}_{SEEDS[0]}"]
        ix = draws(IDS, SEEDS[0], STEPS, BATCH)
        replay[risk] = learn(model, ix, risk, 32)
        require(replay[risk] == old["trace"][:2], "replication before variants")
    with ProcessPoolExecutor(5, mp_context=mp.get_context("fork")) as pool:
        data = dict(pool.map(fit, tasks()))
    require(stamp == sources() and len(data) == len({z["final"] for z in data.values()}) == 30, "complete")
    return dict(sources=stamp, operator=operator, baseline=replay, fits=data, n=len(IDS), steps=STEPS,
                batch=BATCH, torch=str(torch.__version__))


def read_fit():
    item = read("boundary-fits.json")
    require(item["sources"] == sources() and item["operator"] == installed(), "source")
    return item


def restore(root, name, base, fit):
    code, risk, seed = dict(tasks())[name]
    model = network(code, seed, base)
    item = fit["fits"][name]
    file = root/"boundary"/(name+".pt")
    require(digest(file) == item["file"] and weights(model) == item["initial"], "model")
    data = torch.load(file, map_location="cpu", weights_only=True)
    require(all(torch.equal(v, data[k]) for k, v in model.named_buffers()), "controls")
    model.load_state_dict(data, strict=True)
    require(weights(model) == item["final"], "restored")
    return model.eval()


if __name__ == "__main__":
    os.umask(0o077)
    dump(Path("boundary-fits.json"), train(Path(os.environ["GRID_ROOT"])))
