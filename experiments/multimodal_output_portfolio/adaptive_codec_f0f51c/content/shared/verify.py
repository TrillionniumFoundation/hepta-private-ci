"""Verify active NDU owner decisions against independent quantized targets and every legal path."""

import argparse
import hashlib
import json
import subprocess
import time
from functools import partial
from pathlib import Path

import numpy as np
import torch
from learn import restore, sha
from media import load, scores, subset
from native import request
from panel import GROUPS
from score import scoring_target
from test_joint import synthetic

from backward import learn
from dispatch import deliver, header, ranked
from portfolio import FEE, MASK, MENU, SEEDS, SOURCE, read
from settle import Settle


def grant_order(a):
    return ((), (1,), (2,), (1, 2))[a.mask]


def fixed(choice, order, budget, features, path):
    if tuple(order[: len(path)]) != path or sorted(features) != sorted({0, *path}):
        raise ValueError("noncausal trajectory")
    if len(path) < len(order):
        stop = next(j for j, a in enumerate(MENU) if a.mask == sum(path))
        return stop, 0.0, order[len(path)], 1.0
    return choice, 1.0, 0, 0.0


class Account:
    def __init__(self, row, b):
        self.blocks = (row["wav"][0, 16:20], row["frames"][0, 16:20])
        self.left = b
        self.order = []

    def read(self, g):
        if g not in (1, 2) or g in self.order or self.left < 2 * g:
            raise ValueError("purchase")
        self.order.append(g)
        self.left -= 2 * g
        return self.blocks[g - 1].copy()

    def settle(self, path, j, b):
        if path != tuple(self.order) or sum(path) != MASK[j]:
            raise ValueError("grant scope")
        self.left -= int((SOURCE[j] > 0).sum())
        if self.left < 0 or self.left + MENU[j].cost != b:
            raise ValueError("overdraft")


def execute(proc, gate, stats, row, b, letter, control):
    acc = Account(row, b)
    initial, cue = request(row, letter)
    r = deliver(proc, gate, b, initial, cue, acc.read, stats, control)
    acc.settle(r[1], r[0], b)
    return r


def finish(proc):
    proc.stdin.close()
    if proc.stdout.read() or proc.wait(timeout=15):
        raise ValueError("process did not finish")


def force(binary, gate, stats, model):
    tests = [(i, grant_order(a)) for i, a in enumerate(MENU)]
    tests.extend((i, (2, 1)) for i, a in enumerate(MENU) if a.mask == 3)
    row = subset(synthetic(), slice(0, 1))
    same = {}
    with subprocess.Popen(
        [binary], stdin=subprocess.PIPE, stdout=subprocess.PIPE
    ) as proc:
        proc.stdin.write(header(model, len(tests)))
        for j, order in tests:
            r = execute(proc, gate, stats, row, 10, 0, partial(fixed, j, order))
            if r[:2] != (j, order):
                raise ValueError("forced order")
            if same.setdefault(j, r[3]) != r[3]:
                raise ValueError("order affected content")
        finish(proc)
    return {
        "forced_sequences": len(tests),
        "packages": len(same),
        "sealed_files": 4 * len(tests),
        "purchase_order_pairs": len(tests) - len(same),
    }


def natural(binary, gate, stats, model, bank, key, raw, ref, b, subset_n):
    tr, _, _ = read(bank, "train", key, ref)
    test, m, q = read(bank, "diagnostic", key, ref)
    law = learn(tr)
    planned, first = law.execute(test.x, b)
    n = len(planned) if not subset_n else subset_n
    summary = hashlib.sha256()
    charges = 0
    max_abs = 0.0
    selected = []
    amounts = []
    elapsed = []
    depths = []
    kinds = np.zeros(4, dtype=int)
    with subprocess.Popen(
        [binary], stdin=subprocess.PIPE, stdout=subprocess.PIPE
    ) as proc:
        proc.stdin.write(header(model, n))
        for i in range(n):
            idx = i % len(raw["script"])
            row = subset(raw, slice(idx, idx + 1))
            letter = 0 if i < len(raw["script"]) else int(row["script"][0]) * 2 - 1
            before = time.perf_counter_ns()
            j, path, out, digests, used, known = execute(
                proc, gate, stats, row, b, letter, partial(ranked, law)
            )
            elapsed.append(time.perf_counter_ns() - before)
            if j != planned[i] or (path[0] if path else 0) != first[i]:
                raise ValueError("deployed decision changed")
            for g, z in known.items():
                err = float(np.abs(test.x[i, g] - z).max())
                if not np.isfinite(err) or err > 1e-10:
                    raise ValueError(f"feature disagreement {err}")
                max_abs = max(err, max_abs)
            actual = scores(out, scoring_target(row))[0]
            expected = q[i, SOURCE[j], np.arange(4)]
            np.testing.assert_allclose(actual, expected, rtol=0, atol=1e-14)
            net = actual.sum() / 8 + actual.min() / 2 - FEE[j]
            if abs(np.exp(-4 * net) - m[i, j]) > 1e-14:
                raise ValueError("moment changed")
            selected.append(np.exp(-4 * net))
            charges += MENU[j].cost
            depths.append(len(path))
            amounts.append(used)
            kinds += SOURCE[j] > 0
            summary.update(digests)
        finish(proc)
    return {
        "n": n,
        "ce": float(-np.log(np.mean(selected)) / 4),
        "grants": np.bincount(depths, minlength=3).tolist(),
        "total_debit": charges,
        "macs": int(sum(amounts)),
        "max_observation_error": max_abs,
        "edits": kinds.tolist(),
        "sealed_files": 4 * n,
        "hia_calls": n + sum(depths),
        "digest_transcript": summary.hexdigest(),
        "p50_p95_p99_ns": np.percentile(elapsed, [50, 95, 99]).tolist(),
    }


def verify(work, smoke):
    torch.set_num_threads(1)
    binary = work / "session-owner"
    ref = json.loads(
        Path(__file__).resolve().parents[1].joinpath("score_v1.json").read_bytes()
    )
    image = json.loads(Path(__file__).with_name("settle_v1.json").read_bytes())[
        "shared_sha256"
    ]
    gate = Settle(work / "settle-v1.so", image)
    raw = load(work / "rav", GROUPS["diagnostic"])
    panel = work / "content_panel.npz"
    with np.load(panel, allow_pickle=False) as a:
        stats = a["mean"], a["sd"]
    report = {"smoke": smoke, "owner": sha(binary), "hia": image, "models": {}}
    for seed in SEEDS[:1] if smoke else SEEDS:
        key = f"supervised-{seed}"
        info = ref["fits"][key]
        if info["panel"] != sha(panel):
            raise ValueError("training panel")
        net = restore(
            work / "content_fits" / (key + ".pt"), "supervised", seed, info["weight"]
        )
        if seed == SEEDS[0]:
            report["forced"] = force(binary, gate, stats, net)
            print("forced", report["forced"], flush=True)
        item = natural(
            binary,
            gate,
            stats,
            net,
            work / "shared_bank",
            key,
            raw,
            ref,
            6,
            8 if smoke else None,
        )
        report["models"][key] = item
        print(key, item, flush=True)
    if not smoke:
        mean = (
            -np.log(np.mean([np.exp(-4 * t["ce"]) for t in report["models"].values()]))
            / 4
        )
        expected = json.loads(
            Path(__file__).with_name("portfolio_v1.json").read_bytes()
        )["diagnostic"]["supervised"]["6"]["feedback"]["ce"]
        if abs(mean - expected) > 1e-14:
            raise ValueError("aggregate CE")
        report["pooled_ce"] = float(mean)
    return report


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("work", type=Path)
    a.add_argument("result", type=Path)
    a.add_argument("--smoke", action="store_true")
    args = a.parse_args()
    if args.result.exists():
        raise ValueError("new output required")
    r = verify(args.work, args.smoke)
    with args.result.open("x") as f:
        print(json.dumps(r, indent=2, allow_nan=False), file=f)
