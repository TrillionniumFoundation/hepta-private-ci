"""Jointly learn content and adaptive orders on the full paid outcome."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from itertools import product
import json
import multiprocessing as mp
import os
from pathlib import Path
import time

import numpy as np
import torch
from av_data import digest, dump
from exchange import ARMS, RISKS, Program, value, prepare
from filtered_data import parameters
from filtered_solve import design
from joint_dates import SEEDS
from resource_opt import require
from roll_bank import pinned
from syntax_data import draws, load
from syntax_fit import weights, STEPS, BATCH
from verify_ewt import read


def tasks():
    for arm, risk, seed, body in product(ARMS, RISKS, SEEDS, ("centered", "leak", "gru")):
        yield f"{body}_{arm}_{risk}_{seed}", (body, arm, risk, seed)


def sources():
    return {k: digest(k) for k in (
        "EXCHANGE.md", "exchange.py", "test_exchange.py", "exchange_fit.py", "filtered_data.py",
        "filtered_solve.py", "filtered_market.py", "filtered-train.json", "syntax_data.py",
        "syntax_model.py", "syntax_law.py", "syntax_fit.py", "syntax-fits.json",
        "bilateral.py", "roll_bank.py", "spoken-train-panel.json", "debit.py")}


def fit(job):
    name, (body, arm, risk, seed) = job
    dest = ROOT/"exchanges"
    record = dest/(name+".json")
    path = dest/(name+".pt")
    start = time.monotonic()
    idx = draws(IDS, seed, STEPS, BATCH)
    schedule = sha256(idx.tobytes()).hexdigest()
    model = Program(body, seed, STATS, DESIGN)
    init = weights(model)
    if record.is_file():
        old = json.loads(record.read_bytes())
        if (old["stamp"] == STAMP and old["row"]["initial"] == init and
            old["row"]["indices"] == schedule and digest(path) == old["row"]["file"]):
            return name, old["row"]
    action, content = [], []
    for key, p in model.named_parameters():
        (action if key in ("terminal", "calendar", "feedback.weight") else content).append(p)
    require(len(action) == 3, "head")
    optimizer = torch.optim.AdamW([{"params": content, "lr": .002}, {"params": action, "lr": .006}])
    trace = []
    for t, ix in enumerate(torch.from_numpy(idx).unbind(), 1):
        obs = {k: a.index_select(0, ix) for k, a in PANEL.items()}
        optimizer.zero_grad(set_to_none=True)
        obj, y, loss, buy = value(model, obs, arm, risk)
        objective = obj.mean()
        objective.backward()
        norm = torch.nn.utils.clip_grad_norm_(model.parameters(), 1., error_if_nonfinite=True)
        if t in (1, 32, 128, 512, 1024, STEPS):
            trace.append(dict(step=t, objective=objective.item(), grad=norm.item(), reward=y.detach().mean().item(),
                         price=buy.detach().sum(1).mean(0).tolist(), losses=loss.detach().mean((0, 1)).tolist()))
        optimizer.step()
        if t in (512, STEPS):
            print(name, t, round(trace[-1]["objective"], 6), flush=True)
    final = weights(model)
    live = [k for k, p in model.named_parameters() if p.grad is None]
    require(live == (["feedback.weight"] if arm == "schedule" else []), "active parameters")
    require(final != init and (arm == "schedule") == bool((model.feedback.weight == 0.).all()), "fit")
    require(arm != "free" or (model.feedback.weight[5] == 0.).all(), "unused direction")
    torch.save(model.state_dict(), path)
    row = dict(steps=STEPS, trace=trace, seconds=time.monotonic()-start, n=sum(p.numel() for p in model.parameters()),
               action=sum(p.numel() for p in action), initial=init, final=final, indices=schedule,
               file=digest(path), schedule=model.timetable(True).detach().tolist())
    dump(record, dict(stamp=STAMP, row=row))
    return name, row


def saved():
    fit = read("exchange-fits.json")
    require(fit["sources"] == sources() and fit["operator"] == pinned(), "exchange manifest")
    return fit


def restore(root, name, fit):
    body, arm, risk, seed = dict(tasks())[name]
    spec = fit["fits"][name]
    path = root/"exchanges"/(name+".pt")
    require(digest(path) == spec["file"], "weight file")
    model = Program(body, seed, fit["stats"], fit["design"])
    require(weights(model) == spec["initial"], "initialization")
    state = torch.load(path, weights_only=True, map_location="cpu")
    for k, v in model.named_buffers():
        require(torch.equal(v, state[k]), "locked features")
    model.load_state_dict(state, strict=True)
    require(weights(model) == spec["final"] and model.timetable(True).tolist() == spec["schedule"], "restored")
    return model.eval()


def train(root, workers=5):
    global IDS, ROOT, STATS, DESIGN, PANEL, STAMP
    torch.set_num_threads(1)
    data = load(root, "train")
    source, operator = sources(), pinned()
    base, DESIGN = parameters(), design()
    STATS, IDS, ROOT = base["stats"], data["ids"], root
    PANEL = prepare(data, DESIGN)
    STAMP = sha256(json.dumps((source, STATS, DESIGN, operator), sort_keys=True).encode()).hexdigest()
    (root/"exchanges").mkdir(exist_ok=True)
    with ProcessPoolExecutor(workers, mp_context=mp.get_context("fork")) as pool:
        fits = dict(pool.map(fit, tasks()))
    for key, (body, arm, risk, seed) in tasks():
        orig = base["fits"][f"{body}_all_{seed}"]
        row = fits[key]
        require(row["indices"] == orig["indices"] and row["n"]-row["action"] == orig["n"], "matched fits")
        peer = "leak" if body == "centered" else body
        compare = fits[f"{peer}_schedule_mean_{seed}"]
        require(compare["initial"] == row["initial"] and row["action"] == 1143, "paired initialization")
    require(len(fits) == len({v["final"] for v in fits.values()}) == 54 and sources() == source, "all outcomes")
    dump(Path("exchange-fits.json"), dict(fits=fits, stats=STATS, design=DESIGN, operator=operator, sources=source,
         rows=len(IDS), torch=torch.__version__, steps=STEPS, batch=BATCH, workers=workers))


if __name__ == "__main__":
    os.umask(0o077)
    train(Path(os.environ["GRID_ROOT"]))
