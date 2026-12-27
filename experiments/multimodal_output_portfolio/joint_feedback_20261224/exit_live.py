"""Compact the live state after every stop. The source exposes one new prefix at a time."""
import json
import os
from pathlib import Path
import sys
import time
import numpy as np
import torch

from audience_bank import load
from audience_data import dates, read
from audience_live import Stream, decode_text
from audience_network import update
from audience_utility import SPANS, distance, check
from av_data import digest, dump, weights
from dates_native import CHARGE
from debit import UNIT, reserve
from exit_eval import lock, support
from exit_fit import keys, LABELS
from exit_tree import POLICY, CONSTANT, propose
from joint_dates import State, D
from joint_dates_data import normalized
from native_debit import bind, ELF
from resource_opt import require


def select(carry, take):
    if torch.is_tensor(carry):
        return carry[take]
    return tuple(select(a, take) for a in carry)


@torch.inference_mode()
def execute(model, key, count, receive, due, rule, decision=None):
    require(type(rule) is int and 0 <= rule < len(POLICY) and count > 0, "active policy")
    active = np.arange(count)
    end = np.full(count, -1)
    out = np.empty((count, 378))
    log = np.empty((count, 4, 5), dtype=np.int64)
    log.fill(-1)
    raw = None
    first = 0
    amount = np.zeros((count, 4), dtype=int)
    cash = np.full(count, 15*UNIT)
    rem = UNIT
    history = np.zeros(count, int)
    old = np.broadcast_to(model.prior, (count, 378)).copy()
    prev = old
    fixed = key == "lookup_forward_feedback"
    use_distance = fixed or rule != int(CONSTANT[-1])
    if not fixed:
        net = model.networks[key][0]
        state = net.initial(torch.tensor(old, dtype=D))
    for t, last in enumerate(dates()):
        rem -= CHARGE[t]
        require(rem >= 0, "observation")
        length = len(active)
        chunk = np.asarray(receive(active.copy(), first, last), float)
        require(chunk.shape == (length, last-first, 111) and np.isfinite(chunk).all(), "input")
        raw = chunk if raw is None else np.concatenate([raw, chunk], 1)
        _, proposal, hit = model.models[t](raw)
        if use_distance:
            s = distance(proposal, prev, model.scale).sum(1)
            history = 2*history+(s > np.array(model.cuts[t])[history])
        if fixed:
            plan = model.tables[key][2**(t+1)-2+history]
            candidate = proposal
        else:
            state, action, content, _ = update(net, state, torch.tensor(normalized(chunk, model.norm), dtype=D),
                    torch.tensor(np.broadcast_to(model.prior, old.shape), dtype=D),
                    torch.tensor(proposal, dtype=D), torch.tensor(hit, dtype=D), t)
            plan, candidate = action.numpy(), content.numpy()
        require(np.isfinite(plan).all() and plan.min() >= 0. and plan.max() <= 1.+1.e-10, "demand")
        units = np.floor(plan*UNIT).astype(np.int64)
        receipts = [reserve(model.debit, h, a, b) for h, a, b in
                    zip(amount.tolist(), units.tolist(), cash.tolist(), strict=True)]
        require(None not in receipts, "settlement")
        amount, cash = (np.array(v) for v in zip(*receipts))
        log[active, t] = np.column_stack([units, cash+rem])
        new = old.copy()
        for m, (l, r) in enumerate(SPANS):
            new[:, l:r] += (units[:, m:m+1]/UNIT)*(candidate[:, l:r]-model.prior[l:r])
        forced = np.asarray(due(active.copy(), t))
        require(forced.shape == (length,) and forced.dtype == np.bool_, "deadline signal")
        if decision is not None:
            quit_now = decision(t, history.copy(), rule, new, amount, cash)
        else:
            quit_now = POLICY[rule, history << (2-t)] == t if t < 3 else np.ones(length, bool)
        done = forced | quit_now
        out[active[done]] = new[done]
        end[active[done]] = t
        if done.all():
            require(end.min() >= 0, "completeness")
            check(out)
            return out, end, log
        stay = ~done
        active, raw, amount, cash, old = (a[stay] for a in (active, raw, amount, cash, new))
        history, prev = history[stay], proposal[stay]
        if not fixed:
            state = State(select(state.carry, stay), torch.tensor(amount, dtype=D)/UNIT,
                          torch.tensor(cash, dtype=D)[:, None]/UNIT, torch.from_numpy(old))
        first = last
    raise ValueError("unfinished")


def sample(engine, key, batch, deadline, policy, decision=None):
    seen = np.zeros(len(batch), int)
    last_due = np.full(len(batch), -1)
    def receive(active, first, last):
        require(np.array_equal(active, np.unique(active)) and (seen[active] == first).all()
                and (last_due[active] < deadline).all(), "non-repeating, pre-expiry input")
        seen[active] = last
        return batch[active, first:last]
    def due(active, t):
        require((last_due[active] == t-1).all() and (seen[active] == dates()[t]).all(), "event order")
        last_due[active] = t
        return np.full(len(active), t == deadline, bool)
    start = time.perf_counter_ns()
    output, end, log = execute(engine, key, len(batch), receive, due, int(policy), decision)
    ns = time.perf_counter_ns()-start
    require(np.array_equal(seen, np.array(dates())[end]) and np.array_equal(last_due, end),
            "no reads after delivery")
    return output, end, log, ns


def run(root, path, decision=None):
    torch.set_num_threads(1)
    rules = lock()
    record = json.loads(Path("exit-results.json").read_bytes())
    require(all(digest(k) == v for k, v in record["sources"].items()), "frozen evaluation")
    pay = bind(path)
    count = 0
    def debit(*args):
        nonlocal count
        count += 1
        return pay(*args)
    engine = Stream(root, debit)
    stage = "outer"
    d = load(root, stage)
    snap = json.loads(Path("audience-live.json").read_bytes())["panels"][stage]["models"]
    x = read(root, stage)["x"]
    n, w = len(x), weights(d["ids"])
    rng = np.random.default_rng(46101)
    base = int(CONSTANT[-1])
    details = {}
    checks = 0
    for name in LABELS:
        menu = sorted({base, *(k for v in rules.values() for rule in v[name].values()
                                   for k, _ in support(rule))})
        log = {str(k): dict(rows=0, steps=0, reads=0, seconds=[], changed=0, content=0.,
                            delivery=[0]*4, seconds_by_deadline=[0.]*4) for k in menu}
        for key in keys(name):
            path = root/"audience"/(stage+"-live-"+key+".npz")
            require(digest(path) == snap[key]["trace"], "reference snapshots")
            with np.load(path, allow_pickle=False) as z:
                target, receipts = z["out"], z["receipts"]
            for deadline in range(4):
                for start in range(0, n, 96):
                    ix = slice(start, min(n, start+96))
                    batch = x[ix]
                    for k in rng.permutation(menu).tolist():
                        out, end, ledger, ns = sample(engine, key, batch, deadline, k, decision)
                        expected = propose(d["dist"][ix], k).clip(max=deadline)
                        mask = np.arange(4) <= end[:, None]
                        require(np.array_equal(end, expected) and np.array_equal(
                                ledger[mask], receipts[ix][mask]) and (ledger[~mask] == -1).all(), "cutoff")
                        ref = target[ix][np.arange(len(batch)), end]
                        row = log[str(k)]
                        row["changed"] += int((decode_text(out) != decode_text(ref)).sum())
                        row["content"] = max(row["content"], float(abs(out-ref).max()))
                        row["seconds"].append(ns*1.e-9)
                        row["seconds_by_deadline"][deadline] += ns*1.e-9
                        row["rows"] += len(batch)
                        row["steps"] += int((end+1).sum())
                        row["reads"] += int(np.array(dates())[end].sum())
                        row["delivery"] = (np.array(row["delivery"])+np.bincount(end, minlength=4)).tolist()
                        checks += int(mask.sum())*4
        for k in menu:
            row = log[str(k)]
            values = np.array(row.pop("seconds"))
            hist = propose(d["dist"], k)
            row.update(seconds=float(values.sum()), batches=len(values), median=float(np.median(values)),
                       saved=float(w @ np.array([1.5, .75, .25, 0.])[hist]))
            require(row["changed"] == 0 and row["content"] < 1.e-10 and
                    row["rows"] == len(keys(name))*n*4, "matched output")
        for fee in rules:
            for label, spec in rules[fee][name].items():
                s = sum(prob*log[str(k)]["saved"] for k, prob in support(spec))
                require(abs(s-record["models"][fee][name]["measures"][label]["saved"]) < 1.e-10,
                        "recorded savings")
        details[name] = log
        print(name, menu, count, flush=True)
    require(count == checks, "no debit after delivery")
    return dict(models=details, calls=count, clip_count=n, elf=ELF,
                sources={k: digest(k) for k in ("exit_live.py", "exit-results.json", "audience-live.json",
                         "audience_live.py", "audience_network.py", "native_debit.py")})


if __name__ == "__main__":
    dump(Path("exit-live.json"), run(Path(os.environ["AV_CACHE"]), Path(sys.argv[1])))
