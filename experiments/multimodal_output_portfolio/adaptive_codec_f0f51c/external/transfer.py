"""Replay the sealed supervised results using live HCSN, NDU ledger, HIA and four byte payloads."""

import argparse
import hashlib
import json
import os
import subprocess
import time
from functools import partial
from pathlib import Path

import learn
import numpy as np
import torch
from dispatch import deliver, header, ranked
from media import scores, subset
from native import request
from portfolio import FEE, IV, MENU, SEEDS, SOURCE
from score import scoring_target
from settle import Settle
from verify import Account, finish, fixed, grant_order

import confirm
import fit
import freeze
import segments
from evidence import METHODS, ce, cluster
from source import SCRIPTS


def commit(law, budget, features, path):
    # Root only, even if another feature has been observed.
    choice = int(law.plan(features[0][None], budget, False)[0])
    return fixed(choice, grant_order(MENU[choice]), budget, features, path)


def strategies(law, j):
    return (
        partial(fixed, 0, ()),
        partial(fixed, IV, (2,)),
        partial(fixed, j, grant_order(MENU[j])),
        partial(commit, law),
        partial(ranked, law),
    )


def run_method(proc, gate, stats, raw, control, data, m, q, planned, first):
    b = freeze.CAP
    transcript = hashlib.sha256()
    chosen = []
    work = 0
    debit = 0
    errors = 0.0
    latency = []
    depth = []
    edits = np.zeros(4, dtype=int)
    n = len(raw["script"])
    for i in range(2 * n):
        k = i % n
        row = subset(raw, slice(k, k + 1))
        cue = 0 if i < n else 2 * int(row["script"][0]) - 1
        start = time.perf_counter_ns()
        account = Account(row, b)
        initial, letter = request(row, cue)
        j, path, out, proof, macs, z = deliver(
            proc,
            gate,
            b,
            initial,
            letter,
            account.read,
            stats,
            control,
            scripts=tuple(SCRIPTS.values()),
        )
        account.settle(path, j, b)
        latency.append(time.perf_counter_ns() - start)
        if j != planned[i] or (
            first is not None and (path[0] if path else 0) != first[i]
        ):
            raise ValueError("changed decision")
        for g, value in z.items():
            np.testing.assert_allclose(data.x[i, g], value, atol=1e-10, rtol=0)
            errors = max(errors, float(np.abs(data.x[i, g] - value).max()))
        actual = scores(out, scoring_target(row))[0]
        np.testing.assert_allclose(
            actual, q[i, SOURCE[j], np.arange(4)], rtol=0, atol=1e-14
        )
        realized = np.exp(-4 * (actual.sum() / 8 + actual.min() / 2 - FEE[j]))
        if abs(realized - m[i, j]) > 1e-14:
            raise ValueError("mismatched net value")
        chosen.append(realized)
        work += macs
        debit += MENU[j].cost
        depth.append(len(path))
        edits += SOURCE[j] > 0
        transcript.update(proof)
    if work != (60712 + 24640) * len(chosen) + 60672 * sum(depth):
        raise ValueError("dense ledger mismatch")
    return np.asarray(chosen), {
        "n": len(chosen),
        "files": 4 * len(chosen),
        "dense_mac": work,
        "hia": len(chosen) + sum(depth),
        "debit": debit,
        "edits": edits.tolist(),
        "grants": np.bincount(depth, minlength=3).tolist(),
        "sha256": transcript.hexdigest(),
        "max_feature_error": errors,
        "p50_p95_p99_ns": np.percentile(latency, [50, 95, 99]).tolist(),
    }


def replay(root, lock, reported, build):
    torch.set_num_threads(1)
    seal = json.loads(lock.read_text())
    freeze.verify(root, seal)
    old = json.loads(reported.read_text())
    raw, screen = segments.load(root / "bins", "final")
    if old["lock"] != learn.sha(lock) or freeze.canonical(
        old["screen"]
    ) != freeze.canonical(screen):
        raise ValueError("data changed")
    shared = Path(__file__).resolve().parents[1] / "content/shared"
    ref = json.loads((shared / "ndu_rebuild_v1.json").read_text())
    binary = build / "session-owner"
    if learn.sha(binary) != ref["owner"]:
        raise ValueError("unqualified executable")
    gate = Settle(build / "settle-v1.so", ref["hia"])
    x = freeze.presentation(raw, root)
    with np.load(root / "training.npz", allow_pickle=False) as f:
        stats = f["mean"], f["sd"]
    view = old["models"]["supervised"]
    j = seal["validation"]["supervised"]["chosen"]
    result = {
        "reported": learn.sha(reported),
        "owner": ref["owner"],
        "hia_image": ref["hia"],
        "runs": {},
    }
    tables = []
    actors = []
    for seed in SEEDS:
        key = f"supervised-{seed}"
        _, model = fit.recover(root, "supervised", seed)
        law = freeze.restore_law(root, key, seal["controller"][key])
        data, m, q = freeze.infer(raw, x, model)
        decisions, first = confirm.choose(law, data.x, j)
        if confirm.digest(decisions, first, q) != view["seed"][str(seed)]["trace"]:
            raise ValueError("reference changed")
        actual = []
        runs = {}
        with subprocess.Popen(
            [binary], stdin=subprocess.PIPE, stdout=subprocess.PIPE
        ) as proc:
            proc.stdin.write(header(model, len(decisions) * len(METHODS)))
            for name, policy, choice in zip(
                METHODS, strategies(law, j), decisions.T, strict=True
            ):
                value, runs[name] = run_method(
                    proc,
                    gate,
                    stats,
                    raw,
                    policy,
                    data,
                    m,
                    q,
                    choice,
                    first if name == "feedback" else None,
                )
                actual.append(value)
                print(key, name, len(value), runs[name]["debit"], flush=True)
            finish(proc)
        result["runs"][key] = runs
        table = np.column_stack(actual)
        ref_ce = view["seed"][str(seed)]["ce"]
        np.testing.assert_allclose(
            ce(cluster(table, data.group)),
            [ref_ce[k] for k in METHODS],
            atol=1e-14,
            rtol=0,
        )
        tables.append(table)
        actors.append(data.group)
    values = ce(cluster(np.concatenate(tables), np.concatenate(actors)))
    np.testing.assert_allclose(
        values, [view["ce"][k] for k in METHODS], rtol=0, atol=1e-14
    )
    result["ce"] = dict(zip(METHODS, values.tolist(), strict=True))
    result["totals"] = {
        k: sum(row[k] for block in result["runs"].values() for row in block.values())
        for k in ("n", "files", "dense_mac", "hia", "debit")
    }
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in ("root", "seal", "reported", "build", "output"):
        p.add_argument(k, type=Path)
    a = p.parse_args()
    os.umask(0o077)
    freeze.write(a.output, replay(a.root, a.seal, a.reported, a.build))
