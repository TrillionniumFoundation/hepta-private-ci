"""Paired speaker-balanced training. All 54 fits have a fixed compute schedule."""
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
from joint_dates import SEEDS
from resource_opt import require
from roll_bank import pinned
from syntax_data import BODIES, MODES, draws, load, prepare, tensors
from syntax_model import Net, objective

STEPS = 1536
BATCH = 128


def tasks():
    for mode, seed, body in product(MODES, SEEDS, ("centered", "leak", "gru")):
        yield f"{body}_{mode}_{seed}", (body, mode, seed)


def sources():
    return {k: digest(k) for k in ("SYNTAX.md", "SYNTAX_TRAIN.md", "spoken-train-panel.json",
                   "spoken-train-results.json", "syntax_data.py", "syntax_model.py", "syntax_law.py",
                   "syntax_fit.py", "bilateral.py", "roll_bank.py", "spoken_panel.py")}


def weights(net):
    return sha256(b"".join(v.detach().cpu().numpy().tobytes() for v in net.parameters())).hexdigest()


def fit(job):
    name, (body, kind, seed) = job
    start = time.monotonic()
    idx = draws(IDS, seed, STEPS, BATCH)
    schedule = sha256(idx.tobytes()).hexdigest()
    dest = ROOT/"structured"
    log = dest/(name+".json")
    model = Net(body, kind, seed, STATS)
    initial = weights(model)
    if log.is_file():
        prior = json.loads(log.read_bytes())
        if (prior["source"] == STAMP and prior["row"]["initial"] == initial and
            prior["row"]["indices"] == schedule and digest(dest/(name+".pt")) == prior["row"]["file"]):
            return name, prior["row"]
    optimizer = torch.optim.AdamW(model.parameters(), lr=.002)
    monitor = []
    for t, ix in enumerate(torch.from_numpy(idx).unbind(), 1):
        example = {k: a.index_select(0, ix) for k, a in PANEL.items()}
        optimizer.zero_grad(set_to_none=True)
        score, text, mse = objective(model, example)
        score.backward()
        norm = torch.nn.utils.clip_grad_norm_(model.parameters(), 1., error_if_nonfinite=True)
        optimizer.step()
        if t in (1, 32, 128, 512, 1024, STEPS):
            monitor.append(dict(step=t, suffix=text.detach().item(), scale=mse.detach().tolist(),
                                grad=norm.item(), joint=score.detach().item()))
        if t in (512, STEPS):
            print(name, t, round(monitor[-1]["suffix"], 6), flush=True)
    runtime = time.monotonic()-start
    final = weights(model)
    require(final != initial and all(p.grad is not None and torch.isfinite(p).all() for p in model.parameters()),
            "live branches")
    file = dest/(name+".pt")
    torch.save(model.state_dict(), file)
    row = dict(steps=STEPS, trace=monitor, seconds=runtime, n=sum(p.numel() for p in model.parameters()),
               initial=initial, final=final, file=digest(file), indices=schedule)
    dump(log, dict(source=STAMP, row=row))
    return name, row


def restore(root, name, record):
    body, mode, seed = dict(tasks())[name]
    file = root/"structured"/(name+".pt")
    saved = record["fits"][name]
    require(digest(file) == saved["file"], "structured model")
    net = Net(body, mode, seed, record["stats"])
    states = torch.load(file, map_location="cpu", weights_only=True)
    for k, v in net.named_buffers():
        require(torch.equal(v, states[k]), "same control inputs")
    net.load_state_dict(states, strict=True)
    require(weights(net) == saved["final"], "learned weights")
    return net.eval()


def run(root, workers):
    global ROOT, IDS, PANEL, STATS, STAMP
    torch.set_num_threads(1)
    data = load(root, "train")
    raw = sources()
    check = pinned()
    STATS = prepare(data)
    ROOT, IDS, PANEL = root, data["ids"], tensors(data)
    STAMP = sha256(json.dumps((raw, check, STATS), sort_keys=True).encode()).hexdigest()
    (root/"structured").mkdir(exist_ok=True)
    with ProcessPoolExecutor(workers, mp_context=mp.get_context("fork")) as pool:
        fits = dict(pool.map(fit, tasks()))
    for seed in SEEDS:
        require(len({x["indices"] for k, x in fits.items() if k.endswith(str(seed))}) == 1, "same sample")
        for mode in MODES:
            a, b = [fits[f"{body}_{mode}_{seed}"] for body in ("leak", "centered")]
            require(a["initial"] == b["initial"] and a["n"] == b["n"] == 28539, "paired")
    require(len(fits) == 54 and len({r["final"] for r in fits.values()}) == 54, "all fits")
    dump(Path("syntax-fits.json"), dict(fits=fits, stats=STATS, sources=raw, operators=check,
             torch=torch.__version__, steps=STEPS, batch=BATCH, workers=workers, rows=len(IDS)))


if __name__ == "__main__":
    os.umask(0o077)
    run(Path(os.environ["GRID_ROOT"]), 5)
