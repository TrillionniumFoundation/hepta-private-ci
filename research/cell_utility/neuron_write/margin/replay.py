"""Frozen competitor correction, using the first study's scoring and restoration checks."""
import argparse
from hashlib import sha256
from pathlib import Path
from statistics import median

import torch

from ..replay import check, metrics, save, snapshot, timed
from ..solve import batch, cached_bp, capture, index, need, pre, write
from ..source import FILES, VERSIONS, load
from .update import fit

METHODS = ("bounded", "flat", "negative16", "cached_bp")


def construct(net, data, target, method):
    cache = capture(net, data)
    v, info = cached_bp(net, cache, target) if method == "cached_bp" else fit(net, cache, target, method)
    return v, info, cache


def run_task(net, tok, fixture, task, base, i):
    def panel(prefix, keep):
        return batch(tok, [s+task["prompt"] for s in [""]+fixture[prefix]] + fixture[keep])
    target, = tok(task['target_text'], add_special_tokens=False)["input_ids"]
    data = panel("train_prefixes", "dev_preservation")
    clocks = []
    solutions = {}
    for r in range(4):
        order = list(METHODS)
        start = (i+r) % len(order)
        order = order[start:]+order[:start]
        clock = dict(order=order)
        for method in order:
            (v, info, cache), clock[method] = timed(lambda: construct(net, data, target, method))
            if r:
                need(torch.equal(v, solutions[method][0]))
            else:
                solutions[method] = (v, info)
            check(net, base)
        clocks.append(clock)
    test = panel("test_prefixes", "test_preservation")
    ref = capture(net, test)
    default, _ = metrics(net, test, target, 5, ref.baseline)
    row = dict(task=task['id'], original=default, methods={})
    for method in METHODS:
        v, info = solutions[method]
        with write(net, v):
            changed = check(net, base, True)
            dev, raw = metrics(net, data, target, 4, cache.baseline)
            test_scores, _ = metrics(net, test, target, 5, ref.baseline)
            accept = bool(dev["hit"] and dev["kept"] >= 11 and info.get("state") != "invalid")
            err = float((cache.logits(net, v)-raw).abs().max())
            need(err < .005)
            activations = pre(ref.x[5:], v)
            row['methods'][method] = dict(info=info, changed=changed, dev=dev, accepted=accept,
                l2=float((v-cache.before).norm()), test=test_scores, positive_keep=int((activations>0).sum()),
                cache_max_logit_error=err, deployed=test_scores if accept else default)
        check(net, base)
    return row, clocks


def aggregate(rows, times):
    totals, timing = {}, {}
    for method in METHODS:
        group = [row["methods"][method] for row in rows]
        totals[method] = {"accepted": sum(m["accepted"] for m in group),
                          "positive_keep": sum(m["positive_keep"] for m in group),
                          "violations": sum(m["info"].get("violations", 0) for m in group),
                          "passed_solver": sum(m["info"].get("state") == "passed" for m in group),
                          "steps": sum(len(m["info"].get("steps", [])) for m in group)}
        for panel in ("test", "deployed"):
            scores = [m[panel] for m in group]
            totals[method][panel] = {k: sum(s[k] for s in scores) for k in ("hit", "prefixes", "kept")}
            totals[method][panel]["kl"] = sum(s["kl"] for s in scores)/len(scores)
        timing[method] = {}
        for key in ("cpu_ms", "wall_ms"):
            values = [sum(t[r][method][key] for t in times) for r in range(4)]
            timing[method][key] = dict(first=values[0], hot=values[1:], median=median(values[1:]))
    primary, bp = [totals[m]["deployed"] for m in ("bounded", "cached_bp")]
    quality = dict(hit=primary["hit"] > bp["hit"], prefixes=primary["prefixes"] > bp["prefixes"],
                   kept=primary["kept"]/72 >= .95, kl=primary["kl"] <= bp["kl"],
                   steps=totals["bounded"]["violations"] == 0)
    return totals, quality, dict(summary=timing, tasks=times,
        faster=timing["bounded"]["cpu_ms"]["median"] < timing["cached_bp"]["cpu_ms"]["median"])


def run(directory, repo):
    (net, tok, fixture, _, receipt), init = timed(lambda: load(directory, repo))
    base = snapshot(net)
    rows, times = [], []
    for i, task in enumerate(fixture["tasks"]):
        row, clocks = run_task(net, tok, fixture, task, base, i)
        rows.append(row)
        times.append(clocks)
        print(task["id"], "complete", flush=True)
    totals, quality, timing = aggregate(rows, times)
    timing["initialize"] = init
    root = Path(__file__).resolve().parents[1]
    code = {name: sha256((root/name).read_bytes()).hexdigest() for name in
            ("solve.py", "replay.py", "source.py", "margin/update.py", "margin/replay.py")}
    check(net, base)
    return dict(model=receipt["model"], revision=receipt["revision"], code=code,
                summary=totals, quality=quality, rows=rows, versions=VERSIONS,
                source=FILES, restored=True, adoptions=0), timing


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("model", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--repository", default=".")
    args = p.parse_args()
    args.out.mkdir(exist_ok=False)
    r, t = run(args.model, args.repository)
    save(args.out/"results.json", r)
    save(args.out/"timing.json", t)
    print(r['summary'], r['quality'], t['summary'])
