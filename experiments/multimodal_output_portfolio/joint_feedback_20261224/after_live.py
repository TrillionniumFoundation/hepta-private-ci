"""Prefix-only execution with either a settled balance or causally maintained shadow balances."""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import numpy as np
import torch

from after_opt import remaining
from after_paths import compile_plan, frozen, strategies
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
from native_room import bind as load_room, capacity, ELF as ROOM
from novel_train import prefix
from resource_opt import require, aggregate
from room import CAP


class Stream(BankStream):
    def __init__(self, root, debit, room, fit, tables):
        super().__init__(root, debit)
        self.room = room
        self.rules = {}
        for anchor in ("L", "H"):
            values = {}
            for tag in ("ordinary", "script"):
                for name, ratios, actual in strategies(fit, tag, anchor):
                    extra, keep = compile_plan(root, tables, tag, anchor, ratios)
                    a, b = values.setdefault((name, actual), ([], []))
                    a.append(extra)
                    b.append(keep)
            for (name, k), (extra, keep) in values.items():
                self.rules[anchor+"_"+name] = (anchor, k, np.stack(extra), np.stack(keep))

    @torch.inference_mode()
    def run(self, key, receive, stop):
        anchor, actual, extra, keep = self.rules[key]
        slot = "RLH".index(anchor)
        chunks, paid, sent, orders, balance = [], [], [], [], []
        factors = {}
        start, fee = 0, UNIT
        for t, end in enumerate(TIMES):
            fee -= CHARGE[t]
            require(fee >= 0, "observation budget")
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
                cash, held = [CAP]*n, [(0,)*4]*n
            require(n == len(x), "batch")
            chunks.append(x)
            ridge = self.expert[t](np.concatenate(chunks, 1))
            cuts = np.array([v[t] for v in self.threshold])
            bins = 2*bins+(signal(ridge, previous, self.scale) > cuts[known, bins])
            node = 2**(t+1)-2+bins
            z = torch.tensor(normalized(x, self.stats), dtype=D)
            expert = torch.tensor(ridge, dtype=D)
            offers = [ridge]
            for k in ("L", "H"):
                states[k], a, content, _ = self.networks[k].update(states[k], z, prior, expert, flag, t)
                offers.append(content.numpy())
                if k == anchor:
                    paid.append(a.numpy())
            new = extra[known, 0, node].copy()
            for k, s in factors.items():
                new += extra[known, k, node]*s[:, :, None]
            new[:, :, slot] += keep[known, node, None]*paid[-1]
            require(np.isfinite(new).all() and new.min() >= 0. and new.max() <= 1.+1.e-10, "controls")
            take = np.floor(new*UNIT).astype(np.int64)
            if t < actual:
                require(np.array_equal(take[:, :, slot], np.floor(paid[-1]*UNIT))
                        and np.array_equal(take.sum(2), take[:, :, slot]), "protected receipt")
            receipt = [reserve(self.debit, old, added, left) for old, added, left in
                       zip(held, take.sum(2).tolist(), cash, strict=True)]
            require(None not in receipt, "debit")
            held, cash = zip(*receipt)
            for m, (l, r) in enumerate(zip(CUTS, CUTS[1:])):
                for j, v in enumerate(offers):
                    current[:, l:r] += (v[:, l:r]-self.base[l:r])*(take[:, m, j:j+1]/UNIT)
            sent.append(current.copy())
            orders.append(take)
            balance.append(np.array(cash)+fee)
            previous, start = ridge, end
            if stop(t):
                return np.stack(sent, 1), np.stack(orders, 1), np.stack(balance, 1)
            k = t+1
            if actual == k:
                booked = [capacity(self.room, a, b) for a, b in zip(held, cash, strict=True)]
                require(None not in booked, "actual balances")
                factors[k] = np.asarray(booked)/CAP
            elif not actual:
                factors[k] = remaining(np.stack(paid, 1), k)
        raise ValueError("delivery required")


def run(root, image, room):
    record = json.loads(Path("after-results.json").read_bytes())
    fit = json.loads(Path("after-mix-freeze.json").read_bytes())
    require(all(digest(k) == v for section in (record, fit)
                for k, v in section["sources"].items()), "sources")
    data = raw(root, "outer")
    subsets = {tag: read(root, "outer", tag) for tag in ("ordinary", "script")}
    x, y, w = data["x"], data["y"], weights(data["ids"])
    n = len(x)
    debit, scale = bind(image), load_room(room)
    counts = [0, 0]
    def count(fn, i):
        def call(*args):
            counts[i] += 1
            return fn(*args)
        return call

    engine = Stream(root, count(debit, 0), count(scale, 1), fit, frozen(root))
    result = {}
    for key, (_, k, _, _) in engine.rules.items():
        before = counts.copy()
        full = [replay(engine, key, x[j:j+96], 3) for j in range(0, n, 96)]
        out, q, cash = [np.concatenate(items) for items in zip(*full)]
        shift, err = 0., 0.
        for subset, d in subsets.items():
            ix = d["ix"]
            detail = record["outer"][subset]["trace"][key]
            require(sha256(q[ix].astype("<u4").tobytes()).hexdigest() == detail["units"],
                    "posted units "+key+" "+subset)
            _, _, _, ref = deliver(d["prior"], d["y"], d["offers"], q[ix]/UNIT, d["scale"])
            err = max(err, float(abs(out[ix]-ref).max()))
            shift = max(shift, detail["rounding"])
        for end in range(3):
            for i in range(0, n, 71):
                z, a, c = replay(engine, key, x[i:i+71], end)
                require(np.array_equal(a, q[i:i+71, :end+1]) and
                        np.array_equal(c, cash[i:i+71, :end+1]) and
                        abs(z-out[i:i+71, :end+1]).max() < 1.e-10, "short delivery")
        receipt = np.concatenate((q.sum(3), cash[:, :, None]), axis=2)
        net = scores(out, receipt, y, engine.scale)
        ce = aggregate(net.ravel(), np.repeat(w/4., 4), ETA)[0]
        discrepancy = ce-record["outer"]["all"]["policies"][key]["ce"]
        checked = counts[1]-before[1]
        require(abs(discrepancy) <= shift+1.e-10 and err < 1.e-10, "delivered result")
        require(counts[0]-before[0] == 40*n and checked == (4*n*(4-k) if k else 0), "native counts")
        result[key] = dict(ce=ce, delta=discrepancy, output=err, lower=int(cash.min()), scale=checked)
        if len(result) % 4 == 0:
            print(len(result), counts, flush=True)
    size = len(result)*n
    require(len(result) == 48, "rules")
    return dict(models=result, rows=size, debits=counts[0], room=counts[1], stops=size*4,
                coordinates=size*4*171, elf=ELF, scale_elf=ROOM, sources={k: digest(k) for k in (
                    "after-results.json", "after_live.py", "bank_live.py", "joint_dates_check.py",
                    "native_debit.py", "native_room.py", "room-build.json", "room-native.json")})


if __name__ == "__main__":
    result = run(Path(os.environ["AV_CACHE"]), Path(sys.argv[1]), Path(sys.argv[2]))
    dump(Path("after-live.json"), result)
    print(result["debits"], result["room"], max(x["output"] for x in result["models"].values()))
