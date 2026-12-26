"""Stream a sealed four-file response for each publicly classified request."""

import argparse
import hashlib
import json
import os
import subprocess
import time
from pathlib import Path

import assessment as ev
import freeze_public as fp
import numpy as np
import product as pr
import torch
from blend_rule import SEEDS, sample_weights
from freeze_nine import canonical, verify
from live_request import request
from media import scores, subset
from outcome import actual, utility
from policy_tree import MENU
from recursive_value import history
from score_public import dispatch
from screen import load
from select_rule import save, sha
from train_nine import key, restore
from verify import finish

import service
from grouped import Bound

METHOD = "loud-flex-deploy"


def stream(raw, model, stats, cut, threshold, ctrl, build):
    n = len(raw["actor"])
    binary, gate = service.tools(build)
    rows = []
    receipt = hashlib.sha256()
    dense = 0
    times = []
    with subprocess.Popen(
        [binary], stdin=subprocess.PIPE, stdout=subprocess.PIPE
    ) as proc:
        proc.stdin.write(service.header(model, 2 * n))
        for i in range(2 * n):
            started = time.perf_counter_ns()
            initial, account = request(raw, i % n, i >= n)
            cursor = ctrl.cursor(initial, threshold)
            j, bits, out, digest, used = service.serve(
                proc, gate, cursor, stats, cut, initial, account
            )
            times.append(time.perf_counter_ns() - started)
            if cursor.pending is not None or cursor.expected != -1:
                raise ArithmeticError("unsealed")
            dense += used
            receipt.update(digest)
            # Scoring starts only after delivery and decoding.
            truth = subset(raw, slice(i % n, i % n + 1))
            rows.append((j, bits, *scores(out, truth)[0]))
        finish(proc)
    logs = np.array(rows)
    purchases = sum(len(MENU[int(index)].path) for index in logs[:, 0])
    if (
        ctrl.program.calls
        != {"enter": 2 * n, "order": 2 * n + purchases, "advance": purchases}
        or gate.calls["credits"] != 2 * n + purchases
    ):
        raise ArithmeticError("missing action")
    if dense != 2 * n * (service.BEGIN + service.EMIT) + purchases * service.REFINE:
        raise ArithmeticError("unpriced work")
    return logs, {
        "requests": 2 * n,
        "files": 8 * n,
        "macs": dense,
        "seals": receipt.hexdigest(),
        "program": ctrl.proof,
        "calls": ctrl.program.calls,
        "charged": gate.calls["credits"],
        "bits": int(logs[:, 1].sum()),
        "p50_p95_p99_ns": np.percentile(times, [50, 95, 99]).tolist(),
    }


def check(law, expected, reference, panel, logs):
    j, bits = expected
    np.testing.assert_array_equal(logs[:, :2], expected.T)
    q = logs[:, 2:]
    dev = np.abs(actual(panel, j) - q).max()
    if not dev <= 1e-14:
        raise ArithmeticError("different media")
    fee = np.array([MENU[k].cost for k in j])
    value = (q.mean(1) + q.min(1)) / 2 - fee / 128
    observed = -np.expm1(-4 * value) / 4
    prob = sample_weights(law.actor)
    cell = law.b * 4 + law.z
    totals = [
        np.bincount(cell, weights=v * prob, minlength=16)[None]
        for v in (np.ones(len(j)), observed, bits)
    ]
    stats = {
        "J": float(ev.nonlinear(totals, np.ones((1, 1)))[0]),
        "ce": float(-np.log(prob @ np.exp(-4 * value)) / 4),
        "quality": (prob @ q).tolist(),
        "weakest": float(prob @ q.min(1)),
        "mean_bits": float(prob @ bits),
        "mean_credits": float(prob @ fee),
    }
    for metric, item in stats.items():
        np.testing.assert_allclose(item, reference[metric], rtol=0, atol=2e-14)
    return {**stats, "max_quality_error": float(dev)}


def final(repo, study, dest, build, work, primary, refined, score, preview):
    lock = json.loads(primary.read_bytes())
    fitted = json.loads(refined.read_bytes())
    results = json.loads(score.read_bytes())
    expected = json.loads(preview.read_bytes())
    if (
        fitted["primary"] != sha(primary)
        or expected["cohort"] != sha(refined)
        or expected["main_scores"] != sha(score)
        or results["lock"] != sha(primary)
        or fitted["code"] != fp.code()
        or results["stage"] != "final"
        or expected["stage"] != "final"
    ):
        raise ValueError("unbound assessment")
    index, stats, cut, known = verify(study, repo, dest, lock)
    train, _ = load(study, "train", index)
    boundary = fitted["energy_threshold"]
    if pr.threshold(train) != boundary:
        raise ValueError("wrong audio threshold")
    tr = history(train, cut)
    initial = pr.observed(train, boundary)["loud"]
    del train
    raw, info = load(study, "final", index)
    if known & set(raw["actor"]) or canonical(info) != canonical(
        lock["integrity"]["final"]
    ):
        raise ValueError("unsupported population")
    law = history(raw, cut)
    results_live = {}
    for arm in ("E", "S"):
        for seed in SEEDS:
            name = key("hepta", seed, arm)
            _, model = restore(dest, "hepta", seed, arm)
            base = lock["rules"][name]
            grades = fp.panel(dest, "training", name, base["grades"])
            local = fitted["fit"][name]
            tabs = pr.split(tr, utility(grades), initial)
            ctrl = Bound(work, name, local["loud-flex"], tabs)
            logs, proof = stream(raw, model, stats, cut, boundary, ctrl, build)
            full = fp.panel(dest, "final", name, results["grade_digests"][name])
            action = dispatch(law, pr.observed(raw, boundary), base["plans"], local)[
                METHOD
            ]
            comparison = check(
                law, action, expected["details"][name][METHOD], full, logs
            )
            results_live[name] = {**proof, **comparison}
            print(name, proof["requests"], proof["bits"], comparison["J"], flush=True)
    return {
        "cohort": sha(refined),
        "score": sha(preview),
        "runs": results_live,
        "code": {
            k: sha(service.HERE / k)
            for k in (
                "grouped.py",
                "run_grouped.py",
                "service.py",
                "lower.py",
                "build_v1.json",
            )
        },
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in (
        "repo",
        "study",
        "dest",
        "build",
        "work",
        "primary",
        "refined",
        "score",
        "preview",
        "out",
    ):
        p.add_argument(k, type=Path)
    args = vars(p.parse_args())
    torch.set_num_threads(1)
    os.umask(0o077)
    target = args.pop("out")
    save(target, final(**args))
