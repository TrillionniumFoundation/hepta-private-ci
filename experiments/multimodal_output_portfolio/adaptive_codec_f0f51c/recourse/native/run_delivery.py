"""Compare complete Rust/HIA deliveries to an independent empirical portfolio calculation."""

import argparse
import hashlib
import json
import os
import subprocess
import time
from pathlib import Path

import numpy as np
import torch
from assessment import fit, plan_for
from blend_rule import SEEDS, sample_weights
from freeze_nine import canonical, digest, normal, verify
from live_request import request
from measure import early
from media import scores, subset
from outcome import actual, evaluate, utility
from policy_tree import MENU, PRICE
from recursive_value import estimate, history, trace
from screen import groups, load
from select_rule import save, sha
from train_nine import key, restore
from verify import finish

import lower
import service

TESTED = (("E", "flex"), ("S", "flex"), ("E", "commit"))


def stream(build, work, name, model, stats, cut, plan, training, raw):
    binary, gate = service.tools(build)
    _, tables = lower.index(plan)
    evidence = lower.compile_all(work, name, tables)
    controller = service.Controller(work, name, evidence, plan, training)
    count = len(raw["actor"])
    seal = hashlib.sha256()
    macs = 0
    observed = []
    timing = []
    with subprocess.Popen(
        [binary], stdin=subprocess.PIPE, stdout=subprocess.PIPE
    ) as proc:
        proc.stdin.write(service.header(model, 2 * count))
        for i in range(2 * count):
            started = time.perf_counter_ns()
            initial, account = request(raw, i % count, i >= count)
            j, bits, out, receipt, used = service.serve(
                proc, gate, controller, stats, cut, initial, account
            )
            timing.append(time.perf_counter_ns() - started)
            macs += used
            seal.update(receipt)
            # This first access to the target follows native sealing and file decoding.
            truth = subset(raw, slice(i % count, i % count + 1))
            observed.append((j, bits, *scores(out, truth)[0]))
        finish(proc)
    audit = np.asarray(observed)
    orders = audit[:, 0].astype(int)
    grants = sum(len(MENU[j].path) for j in orders)
    if (
        controller.program.calls != {"order": len(audit) + grants, "advance": grants}
        or gate.calls["credits"] != len(audit) + grants
    ):
        raise ArithmeticError("unaccounted transition")
    if macs != (service.BEGIN + service.EMIT) * len(audit) + service.REFINE * grants:
        raise ArithmeticError("dense MAC discrepancy")
    return audit, {
        "program": evidence,
        "requests": 2 * count,
        "files": 8 * count,
        "digest": seal.hexdigest(),
        "actions": controller.program.calls,
        "credits": gate.calls,
        "bits": int(audit[:, 1].sum()),
        "cost": sum(MENU[j].cost for j in orders),
        "macs": macs,
        "p50_p95_p99_ns": np.percentile(timing, [50, 95, 99]).tolist(),
    }


def check(audit, law, grades, plan):
    expected, j, bits = trace(law, utility(grades), plan)
    np.testing.assert_array_equal(audit[:, :2], np.column_stack((j, bits)))
    err = float(np.max(np.abs(actual(grades, j) - audit[:, 2:])))
    if err > 1e-14:
        raise ValueError("media scores changed")
    # Reconstruct both conditional stages from sealed, decoded outputs only.
    q = audit[:, 2:]
    cost = np.array([MENU[int(k)].cost for k in audit[:, 0]]) / 128
    net = 0.5 * (q.mean(axis=1) + q.min(axis=1)) - cost
    u = -np.expm1(-4 * net) / 4
    weights = sample_weights(law.actor)
    ce = -np.log(weights @ np.exp(-4 * net)) / 4
    value = 0.0
    for root in np.unique(law.b):
        mass = weights[law.b == root].sum()
        h = 0.0
        for state in range(4):
            mask = (law.b == root) & (law.z == state)
            if not mask.any():
                continue
            w = weights[mask]
            avg = float(np.average(u[mask], weights=w))
            h += w.sum() * avg * (1 - avg) - PRICE * (w @ audit[mask, 1])
        h /= mass
        value += mass * h * (1 - h)
    if max(abs(expected["J"] - value), abs(expected["ce"] - ce)) > 1e-14:
        raise ArithmeticError("delivered J or CE changed")
    return {"J": float(value), "ce": float(ce), "max_quality_error": err}


def pilot(repo, study, dest, build, work):
    # A model and rendering workload wholly confined to the training set.
    raw, info = load(study, "train", groups(repo))
    stats, cut, source = normal(dest)
    if source != info["panel_sha256"]:
        raise ValueError("wrong source binding")
    report, model = restore(dest, "hepta", 17, "W")
    full = evaluate(raw, model, stats)
    law = history(raw, cut)
    plan = plan_for(fit(law, full), "flex")
    training = estimate(law, utility(full))
    small = early(study)
    audit, result = stream(
        build, work, "initial", model, stats, cut, plan, training, small
    )
    after = check(audit, history(small, cut), evaluate(small, model, stats), plan)
    return {
        **result,
        **after,
        "training_panel": digest(full),
        "weight": report["weight"],
        "nodes": [t.record() for t in plan],
    }


def final(repo, study, dest, build, work, lock_file, result_file):
    lock = json.loads(lock_file.read_bytes())
    result = json.loads(result_file.read_bytes())
    if result["stage"] != "final" or result["lock"] != sha(lock_file):
        raise ValueError("wrong study")
    index, stats, cut, actors = verify(study, repo, dest, lock)
    raw, info = load(study, "final", index)
    if actors & set(raw["actor"]) or canonical(info) != canonical(
        lock["integrity"]["final"]
    ):
        raise ValueError("unexpected final split")
    law = history(raw, cut)
    tr = history(load(study, "train", index)[0], cut)
    outputs = {}
    for seed in SEEDS:
        for arm, mode in TESTED:
            name = key("hepta", seed, arm)
            case = name + "-" + mode
            _, model = restore(dest, "hepta", seed, arm)
            rule = lock["rules"][name]
            plan = plan_for(rule["plans"], mode)
            cached = np.load(
                dest / "training-grades" / (name + ".npy"), allow_pickle=False
            )
            if digest(cached) != rule["grades"]:
                raise ValueError("wrong fitted program")
            training = estimate(tr, utility(cached))
            audit, row = stream(
                build, work, case, model, stats, cut, plan, training, raw
            )
            reference = np.load(
                dest / "final-grades" / (name + ".npy"), allow_pickle=False
            )
            if digest(reference) != result["grade_digests"][name]:
                raise ValueError("unlocked score table")
            accepted = check(audit, law, reference, plan)
            for m in ("J", "ce"):
                if abs(accepted[m] - result["details"][name][mode][m]) > 1e-14:
                    raise ValueError("unexpected decision summary")
            outputs[case] = {**row, **accepted}
            print(case, accepted, row["requests"], row["bits"], flush=True)
    return {"lock": sha(lock_file), "statistic": sha(result_file), "runs": outputs}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in ("repo", "study", "dest", "build", "work", "out"):
        p.add_argument(k, type=Path)
    p.add_argument("--frozen", nargs=2, type=Path)
    a = p.parse_args()
    torch.set_num_threads(1)
    os.umask(0o077)
    args = a.repo, a.study, a.dest, a.build, a.work
    data = final(*args, *a.frozen) if a.frozen else pilot(*args)
    save(
        a.out,
        {
            "runner": sha(Path(__file__)),
            "build": sha(service.HERE / "build_v1.json"),
            **data,
        },
    )
