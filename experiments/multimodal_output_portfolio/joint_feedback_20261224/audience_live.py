"""Deliver ordered and physical drafts from a one-way prefix reader and an actual HIA ledger."""
import json
import os
from pathlib import Path
import sys
import time

import numpy as np
import torch
from audience_allocate import tasks as allocations, tables
from audience_bank import load, read_meta, forecasters
from audience_data import read, dates
from audience_eval import lock, restore, person_scores, comparisons, summary
from audience_network import tasks, update
from audience_utility import SPANS, distance, evaluate
from av_data import digest, dump
from audience_bank import environment
from dates_native import CHARGE
from dates_opt import Process, FEES
from debit import UNIT, reserve, PRICES
from joint_dates import D, State
from joint_dates_check import replay
from joint_dates_data import normalized
from native_debit import bind, ELF
from resource_opt import require


def decode_text(out):
    """Return eight ASCII positions per draft. Never access a target string."""
    alphabet = np.frombuffer(b"abcdefghijklmnopqrstuvwxyz ", dtype=np.uint8)
    idx = out[..., :216].reshape(*out.shape[:-1], 8, 27).argmax(-1)
    return alphabet[idx]


class Stream:
    def __init__(self, root, debit):
        self.debit = debit
        self.prior, self.models = forecasters(read(root, "train"))
        train = load(root, "train")
        self.norm = train["norm"]
        self.scale = train["scale"]
        self.cuts = read_meta("train")["cuts"]
        self.tables = tables(root)
        self.fixed = dict(allocations())
        self.networks = {}
        trained = lock()
        for key, spec in tasks():
            net = restore(root, trained, key, spec, self.scale, self.tables["lookup_neutral_single"])
            self.networks[key] = (net, True)
            self.networks["gate_"+key] = (net, False)

    @torch.inference_mode()
    def run(self, key, receive, stop):
        out, paid, chunks = [], [], []
        first, remaining = 0, UNIT
        for t, last in enumerate(dates()):
            remaining -= CHARGE[t]
            require(remaining >= 0, "observation fee")
            raw = np.array(receive(first, last), dtype=float, copy=True)
            require(raw.ndim == 3 and raw.shape[1:] == (last-first, 111) and len(raw)
                    and np.isfinite(raw).all(), "chunk")
            if not t:
                n = len(raw)
                old = np.broadcast_to(self.prior, (n, 378)).copy()
                previous = old.copy()
                prior = torch.tensor(old, dtype=D)
                held = [(0,)*4]*n
                cash = [15*UNIT]*n
                history = np.zeros(n, int)
                if key in self.networks:
                    net, adjust = self.networks[key]
                    state = net.initial(prior)
            require(len(raw) == n, "batch")
            chunks.append(raw)
            if key == "hold":
                plan = np.zeros((n, 4))
                proposal = old
            else:
                ridge, lookup, match = self.models[t](np.concatenate(chunks, 1))
                if key in self.fixed:
                    source, _, mode = self.fixed[key]
                    signal = distance(lookup, previous, self.scale).sum(1)
                    history = 2*history+(signal > np.array(self.cuts[t])[history])
                    slot = np.full(n, t, int) if mode == "single" else 2**(t+1)-2+history
                    plan = self.tables[key][slot]
                    proposal = lookup if source == "lookup" else ridge
                    previous = lookup
                else:
                    z = torch.tensor(normalized(raw, self.norm), dtype=D)
                    state, a, candidate, _ = update(net, state, z, prior, torch.tensor(lookup, dtype=D),
                                                     torch.tensor(match, dtype=D), t, adjust)
                    plan, proposal = a.numpy(), candidate.numpy()
            require(np.isfinite(plan).all() and np.isfinite(proposal).all()
                    and plan.min() >= 0. and plan.max() <= 1.+1.e-10, "admissible")
            units = np.floor(plan*UNIT).astype(np.int64)
            receipt = [reserve(self.debit, h, a, b) for h, a, b in
                       zip(held, units.tolist(), cash, strict=True)]
            require(None not in receipt, "settlement")
            held, cash = zip(*receipt)
            new = old.copy()
            for i, (l, r) in enumerate(SPANS):
                new[:, l:r] += (units[:, i:i+1]/UNIT)*(proposal[:, l:r]-self.prior[l:r])
            if key in self.networks:
                state = State(state.carry, torch.tensor(held, dtype=D)/UNIT,
                              torch.tensor(cash, dtype=D)[:, None]/UNIT, torch.from_numpy(new))
            paid.append(np.column_stack((units, np.array(cash)+remaining)))
            out.append(new)
            old, first = new, last
            if stop(t):
                return np.stack(out, 1), np.stack(paid, 1)
        raise ValueError("stop condition")


def run(root, image):
    torch.set_num_threads(1)
    raw = bind(image)
    calls = 0
    def debit(*args):
        nonlocal calls
        calls += 1
        return raw(*args)
    ref = json.loads(Path("audience-results.json").read_bytes())
    require(all(digest(k) == v for k, v in ref["sources"].items()), "locked evaluation")
    engine = Stream(root, debit)
    panels, size = {}, 0
    for stage in ("cal", "outer"):
        d = load(root, stage)
        law = Process(environment(d))
        x, y, ids = read(root, stage)["x"], d["y"], d["ids"]
        n = len(x)
        people, models = {}, {}
        for key, expected in ref["panels"][stage]["models"].items():
            trace = root/"audience"/(stage+"-"+key+".npz")
            require(digest(trace) == expected["trace"], "offline path")
            with np.load(trace, allow_pickle=False) as z:
                plan = np.floor(z["a"]*UNIT).astype(np.int64)
                before = z["out"]
            start = time.perf_counter()
            paths = [replay(engine, key, x[i:i+96], 3) for i in range(0, n, 96)]
            spent = time.perf_counter()-start
            out, receipts = [np.concatenate(z) for z in zip(*paths)]
            changed = int((decode_text(out) != decode_text(before)).any(2).sum())
            for end in range(3):
                for i in range(0, n, 71):
                    a, b = replay(engine, key, x[i:i+71], end)
                    require(abs(a-out[i:i+71, :end+1]).max() < 1.e-10 and
                            np.array_equal(b, receipts[i:i+71, :end+1]) and
                            np.array_equal(decode_text(a), decode_text(out[i:i+71, :end+1])),
                            "prefix independence "+key)
            paid = receipts[:, :, :4]
            due = 16*UNIT-(paid @ PRICES).cumsum(1)-(FEES*UNIT).astype(np.int64)
            require(np.array_equal(receipts[:, :, 4], due) and due.min() >= 0, "debit verification")
            diff = abs(plan-paid)
            require(not diff[:, 0].any() and (key in engine.networks or not diff.any()), "first choice")
            v, loss, cost, scores = evaluate(y, out, paid/UNIT, d["scale"])
            stats = summary(d, law, v, loss, cost, scores)
            people[key] = person_scores(v, ids)
            file = root/"audience"/(stage+"-live-"+key+".npz")
            np.savez(file, out=out, receipts=receipts)
            models[key] = dict(**stats, seconds=spent, delta=stats["ce"]-expected["ce"],
                               text_changes=changed, units=int(diff.max()), trace=digest(file))
            size += n
            if len(models) % 7 == 0:
                print(stage, len(models), calls, flush=True)
        panels[stage] = dict(models=models, comparisons=comparisons(people, models))
    require(size == 49*(883+512) and calls == size*40, "all payments")
    return dict(panels=panels, rows=size, calls=calls, stops=size*4, coordinates=size*4*378,
                characters=size*4*8, elf=ELF, sources={k: digest(k) for k in (
                   "audience_live.py", "audience-results.json", "joint_dates_check.py",
                   "debit.py", "native_debit.py", "dates_native.py")})


if __name__ == "__main__":
    os.umask(0o077)
    result = run(Path(os.environ["AV_CACHE"]), Path(sys.argv[1]))
    dump(Path("audience-live.json"), result)
    print(result["calls"], max(abs(r["delta"]) for p in result["panels"].values()
                               for r in p["models"].values()))
