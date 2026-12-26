"""Causal retention of an actual recurrent proposal stream and HIA settlement."""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import numpy as np
import torch

from av_data import CUTS, digest, dump, weights
from av_opt import ETA
from bank_data import raw, read
from bank_live import BankStream
from bank_opt import deliver
from dates_data import TIMES
from dates_live import signal
from dates_native import CHARGE
from debit import reserve, UNIT
from joint_dates import D
from joint_dates_check import replay, scores
from joint_dates_data import normalized
from native_debit import bind, ELF
from novel_train import prefix
from reserve_opt import tasks
from resource_opt import require, aggregate


class Retain(BankStream):
    def __init__(self, root, debit):
        super().__init__(root, debit)
        frozen = json.loads(Path("reserve-freeze.json").read_bytes())
        require(all(digest(k) == v for k, v in frozen["inputs"].items()), "training lock")
        self.extra, self.keep = {}, {}
        for key, spec in tasks():
            path = root/"retention"/(key+"-final.npy")
            require(digest(path) == frozen["models"][key]["table"], "trained parameters")
            values = np.load(path, allow_pickle=False)
            size = 4 if spec[2] == "single" else 30
            require(values.shape == (13*size,), "width")
            label = key.split("_", 1)[1]
            self.extra.setdefault(label, []).append(values[:-size].reshape(size, 4, 3))
            self.keep.setdefault(label, []).append(values[-size:])
        self.extra = {k: np.stack(v) for k, v in self.extra.items()}
        self.keep = {k: np.stack(v) for k, v in self.keep.items()}

    @torch.inference_mode()
    def run(self, key, receive, stop):
        protected, mode, _ = key.split("_")
        sent, orders, balance, chunks = [], [], [], []
        start, fee = 0, UNIT
        for t, end in enumerate(TIMES):
            fee -= CHARGE[t]
            require(fee >= 0, "observation")
            x = np.array(receive(start, end), dtype=float, copy=True)
            require(x.ndim == 3 and x.shape[1:] == (end-start, 111) and
                    len(x) > 0 and np.isfinite(x).all(), "input")
            if t == 0:
                n = len(x)
                known = (~np.isin(prefix(x), self.support)).astype(int)
                flag = torch.tensor(known[:, None], dtype=D)
                prior = torch.tensor(self.base, dtype=D).expand(n, -1)
                states = {k: net.initial(prior) for k, net in self.networks.items()}
                current = prior.numpy().copy()
                previous = current.copy()
                bins = np.zeros(n, int)
                cash, held = [15*UNIT]*n, [(0,)*4]*n
            require(n == len(x), "batch")
            chunks.append(x)
            raw_proposal = self.expert[t](np.concatenate(chunks, 1))
            z = torch.tensor(normalized(x, self.stats), dtype=D)
            expert = torch.tensor(raw_proposal, dtype=D)
            offers = [raw_proposal]
            if mode == "feedback":
                now = signal(raw_proposal, previous, self.scale)
                cuts = np.array([v[t] for v in self.threshold])
                bins = 2*bins+(now > cuts[known, bins])
                index = 2**(t+1)-2+bins
            else:
                index = t
            new = self.extra[key][known, index].copy()
            ratio = self.keep[key][known, index]
            for i, netkey in enumerate(("L", "H"), 1):
                state, a, content, _ = self.networks[netkey].update(
                    states[netkey], z, prior, expert, flag, t)
                states[netkey] = state
                offers.append(content.numpy())
                if netkey == protected:
                    new[:, :, i] += ratio[:, None]*a.numpy()
            require(np.isfinite(new).all() and new.min() >= 0. and new.max() <= 1.+1.e-10, "controls")
            take = np.floor(new*UNIT).astype(np.int64)
            receipt = [reserve(self.debit, old, added, left) for old, added, left in
                       zip(held, take.sum(2).tolist(), cash, strict=True)]
            require(None not in receipt, "debit")
            held, cash = zip(*receipt)
            for m, (l, r) in enumerate(zip(CUTS, CUTS[1:])):
                for k, v in enumerate(offers):
                    current[:, l:r] += (v[:, l:r]-self.base[l:r])*(take[:, m, k:k+1]/UNIT)
            sent.append(current.copy())
            orders.append(take)
            balance.append(np.array(cash)+fee)
            previous, start = raw_proposal, end
            if stop(t):
                return np.stack(sent, 1), np.stack(orders, 1), np.stack(balance, 1)
        raise ValueError("delivery required")


def check(root, image):
    record = json.loads(Path("reserve-results.json").read_bytes())
    require(all(digest(k) == v for k, v in record["sources"].items()), "evaluation")
    data = raw(root, "outer")
    x, y = data["x"], data["y"]
    w = weights(data["ids"])
    fn = bind(image)
    calls = 0

    def counted(*args):
        nonlocal calls
        calls += 1
        return fn(*args)

    engine = Retain(root, counted)
    n = len(x)
    sets = {tag: read(root, "outer", tag) for tag in ("ordinary", "script")}
    records = {}
    for key in engine.extra:
        full = [replay(engine, key, x[i:i+96], 3) for i in range(0, n, 96)]
        out, taken, cash = [np.concatenate(z) for z in zip(*full)]
        error, limit = 0., 0.
        for label, d in sets.items():
            ix = d["ix"]
            ref = record["groups"][label]["deployment"][key]
            require(sha256(np.asarray(taken[ix], dtype="<u4").tobytes()).hexdigest() == ref["units"],
                    "actual shares")
            _, _, _, offline = deliver(d["prior"], d["y"], d["offers"], taken[ix]/UNIT, d["scale"])
            error = max(error, float(abs(out[ix]-offline).max()))
            limit = max(limit, ref["rounding"])
        for end in range(3):
            for i in range(0, n, 71):
                a, b, c = replay(engine, key, x[i:i+71], end)
                require(abs(a-out[i:i+71, :end+1]).max() < 1.e-10 and
                        np.array_equal(b, taken[i:i+71, :end+1]) and
                        np.array_equal(c, cash[i:i+71, :end+1]), "early delivery")
        receipts = np.concatenate([taken.sum(3), cash[:, :, None]], 2)
        value = scores(out, receipts, y, engine.scale)
        ce = aggregate(value.ravel(), np.repeat(w/4., 4), ETA)[0]
        delta = ce-record["groups"]["all"]["policies"][key]["ce"]
        require(abs(delta) < limit+1.e-10 and error < 1.e-10, "joint score")
        records[key] = dict(ce=ce, delta=delta, output=error, lower=int(cash.min()))
    count = n*len(records)
    require(len(records) == 12 and calls == 40*count, "all policies")
    return dict(models=records, rows=count, stops=4*count, calls=calls, coordinates=count*4*171,
                elf=ELF, sources={k: digest(k) for k in (
                    "reserve_live.py", "reserve-results.json", "bank_live.py", "joint_dates_check.py")})


if __name__ == "__main__":
    result = check(Path(os.environ["AV_CACHE"]), Path(sys.argv[1]))
    print(dump(Path("reserve-live.json"), result))
