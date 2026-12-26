"""Run the six exposed tasks. Write aggregate metrics only, never weights."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import time

import torch

from .source import FILES, VERSIONS, load
from .solve import (
    J, PARAMS, batch, cached_bp, capture, direct, full_bp, index, margins,
    need, original, write,
)

METHODS = ("direct", "random", "cached_bp", "full_bp")


def timed(fn):
    start = time.perf_counter_ns(), time.process_time_ns()
    x = fn()
    return x, {"cpu_ms": (time.process_time_ns()-start[1])/1e6,
               "wall_ms": (time.perf_counter_ns()-start[0])/1e6}


def snapshot(net):
    return {k: v.clone() for k, v in net.state_dict().items()}


def check(net, base, edited=False):
    state = net.state_dict()
    need(base.keys() == state.keys())
    different = 0
    for name, param in state.items():
        if not torch.equal(base[name], param):
            need(edited and name in PARAMS and torch.isfinite(param).all())
            mask = base[name] != param
            different += int(mask.sum())
            if name == PARAMS[-1]:
                mask[:, J] = False
            else:
                mask[J] = False
            need(not mask.any())
    return different


@torch.no_grad()
def metrics(net, data, target, count, ref):
    z = net(**data).logits[index(data)]
    need(torch.isfinite(z).all())
    prefix = z[:count]
    keep = z[count:].double().log_softmax(-1)
    base = ref[count:].double().log_softmax(-1)
    return dict(hit=int(prefix[0].argmax() == target),
                prefixes=int((prefix[1:].argmax(-1) == target).sum()),
                kept=int((base.argmax(-1) == keep.argmax(-1)).sum()),
                margin=float(margins(prefix[:1], target)[0]),
                kl=float((base.exp()*(base-keep)).sum(-1).mean())), z


def fit(net, data, target, i):
    clocks = {}
    cache, clocks["capture"] = timed(lambda: capture(net, data))
    before = cache.before
    same = (cache.logits(net, before) - cache.baseline).abs().max()
    need(float(same) < .001)
    results = {}
    plain = lambda: direct(net, cache, target)
    fast = lambda: cached_bp(net, cache, target)
    for name, fn in (("direct", plain), ("cached_bp", fast)):
        results[name], clocks[name+"_first"] = timed(fn)
    results["full_bp"], clocks["full_bp"] = timed(lambda: full_bp(net, data, target))
    results["random"], clocks["random"] = timed(
        lambda: direct(net, cache, target, random_seed=20261225+i))
    clocks["pairs"] = []
    for r in range(3):
        order = ["direct", "cached_bp"]
        if (i+r) % 2:
            order.reverse()
        pair = {"order": order}
        for name in order:
            fresh, pair[name+"_capture"] = timed(lambda: capture(net, data))
            need(torch.equal(fresh.remainder, cache.remainder))
            fn = direct if name == "direct" else cached_bp
            (v, _), pair[name] = timed(lambda: fn(net, fresh, target))
            need(torch.equal(v, results[name][0]))
        clocks["pairs"].append(pair)
    return results, cache, clocks


def one(net, tok, item, fixture, record, i, base):
    prompt = item["prompt"]
    def panel(prefix, keep):
        return batch(tok, [s+prompt for s in [""]+fixture[prefix]] + fixture[keep])
    target, = tok(item["target_text"], add_special_tokens=False)["input_ids"]
    train = panel("train_prefixes", "dev_preservation")
    fits, cache, clocks = fit(net, train, target, i)
    check(net, base)
    # All methods and parameters are now fixed. No test text participates in fitting.
    test = panel("test_prefixes", "test_preservation")
    ref = net(**test).logits[index(test)]
    default, _ = metrics(net, test, target, 5, ref)
    need(default["hit"] == 0)
    row = dict(task=item["id"], original=default, methods={})
    for key in METHODS:
        v, info = fits[key]
        with write(net, v):
            changed = check(net, base, True)
            dev, raw = metrics(net, train, target, 4, cache.baseline)
            gate = bool(dev["hit"] and dev["kept"]/12 >= fixture["min_dev_preservation"])
            scored, _ = metrics(net, test, target, 5, ref)
            err = float((cache.logits(net, v)-raw).abs().max())
            need(err < .005)
            row["methods"][key] = dict(info=info, changed=changed,
                l2=float((v-cache.before).norm()), dev=dev, accepted=gate, test=scored,
                cache_max_logit_error=err, deployed=scored if gate else default)
        check(net, base)
    old = record["candidates"]["same_support_bp"]
    observed = row["methods"]["full_bp"]["test"]
    row["prior_bp"] = dict(hit_delta=observed["hit"]-int(old["test"]["target_top1"]),
        prefixes_delta=observed["prefixes"]-old["test"]["prefix_hits"],
        margin_delta=observed["margin"]-old["test"]["target_margin"],
        last_loss_delta=fits["full_bp"][1]["last"]-old["info"]["loss_history"][-1])
    row["bp_coordinate_max_abs"] = float((fits["full_bp"][0]-fits["cached_bp"][0]).abs().max())
    return row, clocks


def summarize(rows):
    summary = {}
    for name in METHODS:
        group = [r["methods"][name] for r in rows]
        summary[name] = {"accepted": sum(m["accepted"] for m in group)}
        for partition in ("test", "deployed"):
            scores = [m[partition] for m in group]
            summary[name][partition] = {k: sum(s[k] for s in scores) for k in ("hit", "prefixes", "kept")}
            summary[name][partition]["kl"] = sum(s["kl"] for s in scores)/len(rows)
    return summary


def times(clocks):
    result = {}
    for meter in ("cpu_ms", "wall_ms"):
        result[meter] = {}
        for name in ("direct", "cached_bp"):
            def cost(pair):
                return pair[name][meter]+pair[name+"_capture"][meter]
            totals = [sum(cost(t["pairs"][r]) for t in clocks) for r in range(3)]
            result[meter][name] = {"rounds": totals, "median": median(totals),
                                   "solve_only": [sum(t["pairs"][r][name][meter] for t in clocks)
                                                  for r in range(3)]}
        result[meter]["full_bp_once"] = sum(t["full_bp"][meter] for t in clocks)
    return dict(summary=result, tasks=clocks)


def run(directory, repo):
    (net, tok, fixture, prior, receipt), init = timed(lambda: load(directory, repo))
    base = snapshot(net)
    rows, clocks = [], []
    for i, (task, record) in enumerate(zip(fixture["tasks"], prior["records"], strict=True)):
        row, clock = one(net, tok, task, fixture, record, i, base)
        rows.append(row)
        clocks.append(clock)
    check(net, base)
    code = {p.name: sha256(p.read_bytes()).hexdigest() for p in
            (Path(__file__).with_name(n) for n in ("replay.py", "source.py", "solve.py"))}
    summary = summarize(rows)
    timing = times(clocks)
    timing["initialize"] = init
    main = summary['direct']['deployed']
    summary_tests = {k: main[k] > max(summary[m]['deployed'][k] for m in ('full_bp','cached_bp'))
                     for k in ('hit', 'prefixes')}
    summary_tests.update(keep=main['kept']/72 >= .95, kl=main['kl'] <= summary['cached_bp']['deployed']['kl'])
    t = timing["summary"]["cpu_ms"]
    timing["faster"] = t["direct"]["median"] < t["cached_bp"]["median"]
    return dict(model=receipt['model'], revision=receipt['revision'], versions=VERSIONS, source=FILES,
                code=code, summary=summary, quality=summary_tests, rows=rows,
                restored=True, real_users=0, adoptions=0), timing


def save(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+"\n")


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
    print(r["summary"], r["quality"], t["summary"])
