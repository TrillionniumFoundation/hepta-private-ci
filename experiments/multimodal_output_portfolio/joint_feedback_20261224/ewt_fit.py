"""Train paired EWT forecasters. No future teacher forcing, no validation selection."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from itertools import product
import multiprocessing as mp
import os
from pathlib import Path
import time

import numpy as np
import torch
from torch import nn
from av_data import digest, dump
from bilateral import Bilateral
from bounded_risk import PRIMARY, PIVOT, RISK, terms
from ewt_score import LEVEL, TIMES, corpus, letters, undo
from joint_dates import D, SEEDS
from resource_opt import require
from roll_bank import Reissue, cell, pinned

WIDTH = 32
BATCH = 256
STEPS = 1024


def loss(logits, target, risk):
    z = logits.log_softmax(-1).gather(-1, target[:, None, :, None].expand(-1, 4, -1, -1))[..., 0]
    if not risk:
        return -z.mean()
    gap = PIVOT-1.-z/LEVEL
    cost = 0.
    lo, hi = terms(PRIMARY)
    for intensity in RISK:
        speed = 4.*intensity/(hi-lo)
        extra = (torch.logaddexp(torch.zeros_like(gap), speed*gap)-np.log(2.))/speed
        cost = cost+.5*np.exp(-intensity*PIVOT)*(1./intensity+lo*gap+(hi-lo)*extra)
    return cost.mean()


class Language(nn.Module):
    signal_pair = Bilateral.signal_pair

    def __init__(self, body, seed):
        super().__init__()
        require(body in ("leak", "centered"), "case")
        torch.manual_seed(seed)
        self.centered = body == "centered"
        self.mixture = 0.
        knots = cell.table("roll")
        self.q, self.rest = cell.equilibrium(knots)
        self.register_buffer("knots", torch.tensor(knots[:, :2], dtype=D))
        self.embed = nn.Embedding(27, WIDTH, dtype=D)
        self.contract = nn.Parameter(torch.zeros(WIDTH, 2, dtype=D))
        self.mix = nn.Linear(WIDTH, WIDTH, bias=False, dtype=D)
        self.first = nn.Linear(WIDTH+4, 128, dtype=D)
        self.head = nn.Linear(128, 216, dtype=D)
        self.register_buffer("date", torch.eye(4, dtype=D))

    def forward(self, visible):
        n, last = visible.shape
        require(last in TIMES, "cut")
        carry = None
        states = []
        kind = Bilateral if self.centered else Reissue
        for t, row in enumerate(self.embed(visible).unbind(1), 1):
            if carry is None:
                carry = kind.blank(self, row)
            carry = kind.frame(self, row+self.mix(carry[0]), carry)
            if t in TIMES:
                states.append(carry[0])
        z = torch.cat((torch.stack(states, 1), self.date[None, :len(states)].expand(n, -1, -1)), 2)
        return self.head(torch.tanh(self.first(z))).reshape(n, len(states), 8, 27)


def fingerprint(net):
    return sha256(b"".join(p.detach().numpy().tobytes() for p in net.parameters())).hexdigest()


def fit(spec):
    body, objective, seed = spec
    name = f"{body}_{objective}_{seed}"
    model = Language(body, seed)
    initial = fingerprint(model)
    rng = np.random.default_rng(seed)
    idx = rng.integers(len(DATA["train"]), size=(STEPS, BATCH))
    optim = torch.optim.AdamW(model.parameters(), lr=.003)
    start = time.perf_counter()
    stages = []
    for t, batch in enumerate(idx, 1):
        data = torch.tensor(DATA["train"][batch], dtype=torch.long)
        optim.zero_grad(set_to_none=True)
        logits = model(data[:, :8])
        score = loss(logits, data[:, 8:], objective == "risk")
        score.backward()
        norm = nn.utils.clip_grad_norm_(model.parameters(), 1., error_if_nonfinite=True)
        optim.step()
        if t in (1, 16, 64, 256, 512, STEPS):
            stages.append(dict(step=t, value=float(score.detach()), norm=float(norm)))
            if t in (256, STEPS):
                print(name, t, round(float(score.detach()), 6), flush=True)
    seconds = time.perf_counter()-start
    final = fingerprint(model)
    require(initial != final and all(p.grad is not None for p in model.parameters()), "real update")
    r = dict(initial=initial, final=final, order=sha256(idx.tobytes()).hexdigest(), trace=stages,
             size=sum(p.numel() for p in model.parameters()), seconds=seconds)
    pred = {}
    model.eval()
    with torch.inference_mode():
        for key in ("dev", "test"):
            x = torch.tensor(DATA[key][:, :8], dtype=torch.long)
            p = torch.cat([model(v).softmax(-1) for v in x.split(BATCH)]).numpy()
            for i, t in enumerate(TIMES):
                short = model(x[:32, :t]).softmax(-1)[:, -1].numpy()
                require(abs(short-p[:32, i]).max() < 2.e-12, "future leakage")
            r[key] = dict(action=letters(p, DATA, key))
            pred[key] = p
            if objective == "risk":
                r[key]["linked"] = letters(undo(p), DATA, key)
    file = ROOT/(name+".npz")
    np.savez(file, **pred)
    r["predictions"] = digest(file)
    torch.save(model.state_dict(), ROOT/(name+".pt"))
    return name, r


def jobs():
    return list(product(("centered", "leak"), ("log", "risk"), SEEDS))


def run():
    global DATA, ROOT
    torch.set_num_threads(1)
    DATA, ROOT = corpus(), Path(os.environ["EWT_ROOT"])
    sources = {k: digest(k) for k in ("ewt-data.json", "ewt_score.py", "ewt_fit.py", "roll_bank.py",
                                       "bilateral.py", "bounded_risk.py", "rebalance_price.py")}
    check = pinned()
    with ProcessPoolExecutor(4, mp_context=mp.get_context("fork")) as pool:
        fits = dict(pool.map(fit, jobs()))
    for seed in SEEDS:
        same = [r for k, r in fits.items() if k.endswith(str(seed))]
        require(len(same) == 4 and all(len({r[k] for r in same}) == 1 for k in ("size", "order", "initial")),
                "paired trial")
    dump(Path("ewt-fits.json"), dict(models=fits, sources=sources, code=check, torch=torch.__version__,
                                     steps=STEPS, batch=BATCH))


if __name__ == "__main__":
    run()
