"""Retrospective two-panel latency diagnostic. Reads only archived local files."""
import argparse
from collections import Counter
from datetime import datetime
from functools import lru_cache
import hashlib
from itertools import groupby
import json
import math
from pathlib import Path
from statistics import median
import struct
import sys
from typing import NamedTuple

sys.dont_write_bytecode = True
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import check_october
import mode4
from clock_organ.organ import R, W, Slot
from trace804 import PANEL, alarm, avg, digest, label, nll, pinned

OCTOBER = "75c3a92b8a13d968a33be03904c4a52294d679c8eb853085c601276f9de19b27"
PROTOCOL = "aac8d4e00e7da772acc78c6413217bea849ead6952bba3d32538d8c4f53d17de"
WEIGHTS = "bfcab379f1321fd2991918865be8b0bf7c8fe3de4ca0d191223a9f6566cfe37d"
SLOT = "5ea1d39ba9b7535898a55ced1952258077e96953faac10ba2197958870e9a650"
pinned(HERE/"PROTOCOL_ZH.md", PROTOCOL)
pinned(HERE.parent/"MODE4_WEIGHTS.json", WEIGHTS)
pinned(HERE.parent/"clock_organ"/"organ.py", SLOT)
RESTORE, FIXED = mode4.load_weights()
PERSIST = mode4.compile_law(1.)
REFERENCE = "update_fixed"
MAIN = "creation_joint"
ARMS = {
    "update": ("fixed", "exp", "joint"),
    "creation": ("fixed", "exp", "joint", "hcsn", "theta"),
    "watermark_update": ("fixed",), "watermark_creation": ("joint",),
    "hour_update": ("fixed",), "hour_creation": ("joint",),
}
DROP = ("watermark", "hour")


class Item(NamedTuple):
    creation: int
    update: int
    ident: int
    y: int


def epoch(x):
    return x if type(x) is int else int(datetime.fromisoformat(x).timestamp())


def item(r):
    obj = Item(epoch(r["created_at"]), epoch(r["updated_at"]), r["id"], label(r))
    assert obj.creation <= obj.update and type(obj.ident) == int
    return obj


@lru_cache(None)
def survival(v, analytic):
    if analytic:
        h = (111*math.exp(-.75*v) + 44*math.exp(-1.125*v))/155
        th = float(W@np.exp(-R*v))
    else:
        slot = Slot("f64")
        remaining = v
        while remaining > 1e6:
            slot.step(1e6)
            remaining -= 1e6
        slot.step(remaining)
        h, th = slot.survival()
        floor = 1-.5*(91/144+4/9)
        h = (h-floor)/(1-floor)
        assert min(h, th) >= -1e-13 and max(h, th) <= 1+1e-13
        h, th = min(1., max(0., h)), min(1., max(0., th))
    return dict(hcsn=h, theta=th, joint=(h+th)/2)


@lru_cache(None)
def retention(clock, v, analytic):
    if clock == "fixed" or v is None or v == 1.:
        return .75
    if clock == "exp":
        return math.exp(math.log(.75)*v)
    s = survival(v, analytic)[clock]
    power = math.log(.75)/math.log(survival(1., analytic)[clock])
    return s**power


def gaps(history, now, order):
    stamps = [getattr(r, order) for r in history]
    diffs = [b-a for a, b in zip(stamps, stamps[1:]+[now])]
    if not diffs:
        return ()
    assert min(diffs) >= 0 and diffs[-1] > 0
    positive = [d for d in diffs[:-1] if d > 0]
    if not positive:
        return tuple(None for _ in history)
    scale = median(positive)
    return tuple(d/scale for d in diffs)


def forward(history, now, order, clock):
    """Only already received rows reach the model. Replay newly ordered evidence."""
    state = FIXED.initial
    for r, v in zip(history, gaps(history, now, order), strict=True):
        rho = retention(clock, v, False)
        op = FIXED.transition[r.y] if rho == .75 else (
            (1-rho)*RESTORE.transition[r.y]+rho*PERSIST.transition[r.y])
        state = mode4.simplex(op@state)
    return float(FIXED.success@state)


def alternate(history, now, order, clock):
    """Independent unnormalized regime likelihoods, direct exponential readout."""
    scaled = gaps(history, now, order)
    rates = [retention(clock, v, True) for v in scaled]
    evidence = prediction = 0.
    for prior, lo, hi, x in mode4.MODES:
        q = x/1000
        a, b = prior*(1-q)/1000, prior*q/1000
        lo, hi = lo/1000, hi/1000
        for r, rho in zip(history, rates, strict=True):
            a *= (1-lo) if r.y else lo
            b *= (1-hi) if r.y else hi
            restore = (a+b)*(1-rho)
            a, b = a*rho+restore*(1-q), b*rho+restore*q
        evidence += a+b
        prediction += a*(1-lo)+b*(1-hi)
    return prediction/evidence


def sort_context(rows, order):
    return tuple(sorted(rows, key=lambda r:(getattr(r, order), r.ident))[-8:])


def snapshots(delivered):
    out = {}
    for k in ARMS:
        policy, _, order = k.rpartition("_")
        out[k] = sort_context(delivered[policy], order)
    return out


def reconstruct(records, now):
    # Flip all hidden labels and move all still-hidden availability times later.
    poisoned = [r if r.update < now else r._replace(update=r.update+86401, y=1-r.y) for r in records]
    visible = [r for r in poisoned if r.update < now]
    no_late = [r for r in visible if not any(q.update < r.update and q.creation > r.creation
                                           for q in visible)]
    timely = [r for r in visible if r.update <= r.creation+3600]
    return snapshots({"":visible, "watermark":no_late, "hour":timely})


def replay(row, audit, mismatches, stream_hash):
    target = [item(r) for r in row["targets"]]
    records = [item(r) for r in row["history"]]+target
    assert len(set(r.ident for r in records)) == len(records)
    requests = [(r.creation, 0, r.ident, None) for r in target]
    arrivals = [(r.update, 1, r.ident, r) for r in records]
    predictions = {}
    delivered = {key:[] for key in ("", *DROP)}
    watermark = -1
    last_query = max(r.creation for r in target)
    for now, events in groupby(sorted(requests+arrivals), key=lambda event:event[0]):
        if now > last_query:
            break
        batch = list(events)
        for _, phase, ident, _ in batch:
            if phase:
                continue
            assert all(r.update < now for r in delivered[""])
            observed = snapshots(delivered)
            independent = reconstruct(records, now)
            assert observed == independent
            audit["hidden_flips"] += sum(r.update >= now for r in records)
            audit["same_second_hidden"] += sum(r.update == now for r in records)
            assert len(observed["update"]) == len(observed["creation"]) == 8
            if observed["update"] != observed["creation"]:
                audit["reordered_queries"] += 1
                if set(observed["update"]) != set(observed["creation"]):
                    audit["membership_changed_queries"] += 1
            values = {}
            for k, arms in ARMS.items():
                policy, _, order = k.rpartition("_")
                context = observed[k]
                if policy:
                    audit[k+"_context_changed"] += int(context != observed[order])
                    audit[k+"_short"] += int(len(context) < 8)
                    audit[k+"_empty"] += int(len(context) == 0)
                else:
                    scaled = gaps(context, now, order)
                    audit[k+"_no_scale"] += int(None in scaled)
                    audit[k+"_zero_gaps"] += scaled.count(0.)
                for arm in arms:
                    name = k+"_"+arm
                    p = forward(context, now, order, arm)
                    q = alternate(independent[k], now, order, arm)
                    assert 0 < p < 1 and 0 < q < 1
                    assert all(alarm(p, c) == alarm(q, c) for c in (1, 5))
                    mismatches[name] = max(mismatches[name], abs(p-q))
                    values[name] = p
            predictions[ident] = values
            stream_hash.update(struct.pack(">Q", ident))
            for name in sorted(values):
                stream_hash.update(struct.pack(">d", values[name]))
        # Simultaneous updates see only the maximum from strictly earlier batches.
        for _, phase, _, r in batch:
            if not phase or now == last_query:
                continue
            delivered[""].append(r)
            audit["visible_before_last_query"] += 1
            if r.creation >= watermark:
                delivered["watermark"].append(r)
            else:
                audit["watermark_dropped"] += 1
                audit["watermark_dropped_failures"] += 1-r.y
            if r.update-r.creation <= 3600:
                delivered["hour"].append(r)
            else:
                audit["hour_dropped"] += 1
                audit["hour_dropped_failures"] += 1-r.y
        watermark = max([watermark]+[r.creation for _, phase, _, r in batch if phase])
    assert len(predictions) == len(target)
    return [(predictions[r.ident], r.y) for r in target]


def counts(flat, name, c):
    fp = sum(y and alarm(p[name], c) for p, y in flat)
    fn = sum(not y and not alarm(p[name], c) for p, y in flat)
    return dict(false_alarms=fp, missed=fn, cost=fp+c*fn)


def compare(name, other, per_repo, flat, metrics):
    d = [a-b for a, b in zip(per_repo[name], per_repo[other], strict=True)]
    leave = [avg(d[:j]+d[j+1:]) for j in range(len(d))]
    stats = dict(brier_delta=avg(d), nll_delta=metrics[name]["nll"]-metrics[other]["nll"],
                 leave_one_min=min(leave), leave_one_max=max(leave),
                 wins_ties_losses=[sum(v < 0 for v in d), d.count(0.), sum(v > 0 for v in d)],
                 predictions_changed=sum(abs(p[name]-p[other]) > 1e-12 for p, _ in flat))
    for c in (1, 5):
        k = "cost"+str(c)
        new = sum(not y and alarm(p[other], c) and not alarm(p[name], c) for p, y in flat)
        rescued = sum(not y and not alarm(p[other], c) and alarm(p[name], c) for p, y in flat)
        stats[k] = dict(new_misses=new, rescued=rescued, delta=metrics[name][k]["cost"]-metrics[other][k]["cost"])
    stats["gates"] = dict(brier=stats["brier_delta"] < 0, nll=stats["nll_delta"] < 0,
                          leave_one=max(leave) < 0, no_new_misses=not any(stats[k]["new_misses"] for k in ("cost1", "cost5")))
    stats["passed"] = all(stats["gates"].values())
    return stats


def panel(rows):
    audit, mismatch = Counter(), Counter()
    stream_hash = hashlib.sha256()
    groups = [replay(r, audit, mismatch, stream_hash) for r in rows if r["targets"]]
    flat = [item for group in groups for item in group]
    per_repo = {k:[avg((p[k]-y)**2 for p, y in g) for g in groups] for k in flat[0][0]}
    metrics = {k:dict(brier=avg(v), nll=avg(nll(p[k], y) for p, y in flat),
                      cost1=counts(flat, k, 1), cost5=counts(flat, k, 5)) for k, v in per_repo.items()}
    comparisons = {}
    pairs = [(MAIN, k) for k in (REFERENCE, "creation_fixed", "creation_exp", "update_joint",
                                    "creation_hcsn", "creation_theta")]
    pairs += [(policy+"_"+k, k) for policy in DROP for k in (REFERENCE, MAIN)]
    for arm, ref in pairs:
        comparisons[arm+"_vs_"+ref] = compare(arm, ref, per_repo, flat, metrics)
    assert max(mismatch.values()) < 1e-4
    assert mismatch[MAIN] < 1e-8
    return dict(repositories=len(groups), queries=len(flat), failures=sum(1-y for _, y in flat),
                audit=dict(audit), analytic_max_abs=dict(mismatch), metrics=metrics,
                comparisons=comparisons, forecast_sha256=stream_hash.hexdigest())


def check_regular():
    max_error = 0.
    for bits in range(256):
        r = tuple(Item(i, i, i, (bits>>(7-i))&1) for i in range(8))
        fixed = FIXED.forward([v.y for v in r])
        for arm in ARMS["creation"]:
            max_error = max(max_error, abs(forward(r, 8, "creation", arm)-fixed))
    assert max_error < 1e-13
    return dict(contexts=256, max_abs=max_error)


def run(source):
    pinned(HERE.parent/"OCTOBER_PANEL.json", OCTOBER)
    a = panel(json.loads(pinned(source/"INPUT.json", PANEL)))
    b = panel(check_october.read_data(HERE.parent/"OCTOBER_PANEL.json"))
    for d, n, prior in ((a, 804, .03635238752494711), (b, 399, .02921856)):
        assert d["queries"] == n and abs(d["metrics"][REFERENCE]["brier"]-prior) < 1e-8
    comparisons = {name:a["comparisons"][name]["passed"] and b["comparisons"][name]["passed"]
                   for name in a["comparisons"] if name.startswith(MAIN+"_vs_")}
    return dict(scope="Known panels, retrospective diagnostic, no tuning", original=a, october=b,
                stable_comparisons=comparisons, passed=comparisons[MAIN+"_vs_"+REFERENCE],
                regular=check_regular(), numpy=np.__version__,
                exponents={k:math.log(.75)/math.log(v) for k, v in survival(1., False).items()},
                sha256=dict(original=PANEL, october=OCTOBER, protocol=PROTOCOL, mode4=WEIGHTS, slot=SLOT,
                            script=digest(Path(__file__).read_bytes())))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path, help="directory with the original pinned INPUT.json")
    print(json.dumps(run(p.parse_args().source), sort_keys=True, indent=2, allow_nan=False))
