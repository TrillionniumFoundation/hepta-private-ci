"""Expose a neural proposal before weighting. The internal virtual ledger does not debit the real one."""
import json
import os
from pathlib import Path
import sys
import numpy as np
import torch

from audience_bank import load
from audience_data import dates, read
from audience_network import update
from audience_utility import SPANS, check, distance
from av_data import digest, dump
from bilateral import tasks
from bilateral_live import Runtime, lock
from bilateral_stop import inputs
from dates_opt import FEES
from debit import UNIT, PRICES
from exit_live import select
from joint_dates import D, State, SEEDS
from joint_dates_data import normalized
from resource_opt import require

BODIES = ("leak", "centered")


def generate(body, seed):
    return f"{body}_adaptive_joint_{seed}"


class Proposal:
    def __init__(self, engine, net, n):
        self.engine, self.net = engine, net
        self.chunks = None
        self.old = np.broadcast_to(engine.prior, (n, 378)).copy()
        self.prev = self.old.copy()
        self.balance = np.full(n, 15*UNIT)
        self.units = np.zeros((n, 4), np.int64)
        self.history = np.zeros(n, int)
        self.state = self.net.initial(torch.tensor(self.old, dtype=D))
        self.t = self.first = 0

    @torch.inference_mode()
    def step(self, raw):
        t = self.t
        model = self.engine
        n = len(self.old)
        last = dates()[t]
        require(raw.shape == (n, last-self.first, 111) and np.isfinite(raw).all(), "new prefix")
        self.chunks = raw if self.chunks is None else np.concatenate((self.chunks, raw), 1)
        _, lookup, match = model.models[t](self.chunks)
        signal = distance(lookup, self.prev, model.scale).sum(1)
        self.history = 2*self.history+(signal > np.array(model.cuts[t])[self.history])
        self.prev = lookup
        nxt, a, c, _ = update(self.net, self.state, torch.tensor(normalized(raw, model.norm), dtype=D),
                  torch.tensor(np.broadcast_to(model.prior, self.old.shape), dtype=D),
                  torch.tensor(lookup, dtype=D), torch.tensor(match, dtype=D), t)
        proposal = c.numpy()
        check(proposal)
        amount = np.floor(a.numpy()*UNIT).astype(np.int64)
        self.units += amount
        self.balance -= amount @ PRICES
        require(amount.min() >= 0 and self.units.max() <= UNIT and self.balance.min() >= 0, "virtual account")
        out = self.old.copy()
        for j, (l, r) in enumerate(SPANS):
            out[:, l:r] += amount[:, j:j+1]/UNIT*(proposal[:, l:r]-model.prior[l:r])
        self.old = out
        self.state = State(nxt.carry, torch.tensor(self.units, dtype=D)/UNIT,
                           torch.tensor(self.balance, dtype=D)[:, None]/UNIT, torch.from_numpy(out))
        self.t, self.first = t+1, last
        return proposal, amount, self.history.copy()

    def restrict(self, keep):
        for key in ("old", "history", "chunks", "prev", "units", "balance"):
            setattr(self, key, getattr(self, key)[keep])
        self.state = State(*select(tuple(self.state), keep))


def observe(engine, net, raw):
    track = Proposal(engine, net, len(raw))
    history, contents, quantities, drafts, bills = [], [], [], [], []
    for t, last in enumerate(dates()):
        content, units, h = track.step(raw[:, track.first:last])
        history.append(h)
        contents.append(content)
        quantities.append(units)
        drafts.append(track.old)
        bills.append(np.column_stack((units, track.balance+int((1.-FEES[t])*UNIT))))
    return tuple(np.stack(r, 1) for r in (history, contents, quantities, drafts, bills))


def run(root, image, stage):
    torch.set_num_threads(1)
    require(stage in ("cal", "outer"), "research corpus")
    engine = Runtime(root, image, lock())
    raw = read(root, stage)["x"]
    _, panel, records = inputs(root, stage)
    dest = root/"rebalance"
    dest.mkdir(exist_ok=True)
    result = {}
    for body in BODIES:
        for seed in SEEDS:
            key = generate(body, seed)
            net = engine.fetch(key, dict(tasks())[key])
            batches = [observe(engine, net, raw[i:i+96]) for i in range(0, len(raw), 96)]
            h, c, q, out, bill = (np.concatenate(r) for r in zip(*batches))
            file = root/"bilateral"/(stage+"-"+key+".npz")
            require(records[key]["trace"] == digest(file), "pinned inputs")
            with np.load(file, allow_pickle=False) as prior:
                err = float(abs(prior["out"]-out).max())
                require(np.array_equal(prior["receipts"], bill) and err < 1.e-11 and
                        np.array_equal(h, panel["dist"]), "virtual contract")
            archive = dest/f"{stage}-{key}.npz"
            np.savez(archive, proposals=c, amounts=q)
            result[key] = dict(trace=digest(archive), error=err, empty=int((q == 0).sum()))
            print(key, err, int((q == 0).sum()), flush=True)
    return dict(stage=stage, models=result, n=len(raw), sources={k: digest(k) for k in
            ("REBALANCE.md", "rebalance_stream.py", "audience_network.py", "bilateral.py",
             "bilateral-"+stage+"-live.json", "bilateral-freeze.json", "audience-"+stage+"-bank.json")})


if __name__ == "__main__":
    os.umask(0o077)
    split = sys.argv[2]
    dump(Path("rebalance-"+split+"-inputs.json"), run(Path(os.environ["AV_CACHE"]), Path(sys.argv[1]), split))
