"""Conditional one-column writes. All detection uses the input stream and registered keys."""

import json
from pathlib import Path
import sys

import torch
from torch.nn.functional import normalize

from abandonment import velocity, transmit, quotes_to_coordinates
from quotes import Q0
from external_select import parts, load
from external_suite import atomic, array_hash, solve, measure
from vocab_math import activate, POS
from vocab_model import Backbone, timer, digest
from vocab_experiment import scores

ARMS = ["residual", "strong"]


def keys(model, subject):
    options = (tuple(model.encode(subject)), tuple(model.encode(" " + subject)))
    return list(dict.fromkeys(options))


def geometry(m, subjects):
    """Freeze one strictly positive separation for all registered keys, without test labels."""
    dictionary = normalize(m.net.gpt_neox.embed_in.weight.double())
    tokens = torch.tensor(sorted({t for s in subjects for k in keys(m, s) for t in k}))
    least = 4.0
    for ids in tokens.split(64):
        diff = 2.0 - 2.0 * dictionary[ids] @ dictionary.T
        diff[torch.arange(len(ids)), ids] = torch.inf
        i = int(diff.argmin())
        a, b = divmod(i, len(dictionary))
        # Compare the minimizing entry to a direct squared-distance calculation.
        raw = float((dictionary[ids[a]] - dictionary[b]).square().sum())
        if abs(raw - float(diff.min())) > 1e-11:
            raise ArithmeticError("normalization")
        least = min(least, raw)
    assert least > 1e-5
    return dictionary, dict(
        unique=len(tokens),
        min_squared=least,
        cutoff=0.5 * least,
        tensor_digest=digest(tokens),
        norm_error=float((dictionary.square().sum(1) - 1).abs().max()),
    )


def gate(ids, desc, dictionary, cutoff):
    tokens = torch.tensor(ids)
    hits = torch.zeros(len(ids), dtype=torch.bool)
    empty = torch.ones(len(ids), dtype=torch.float64)
    for seq in desc:
        n = len(seq)
        if n > len(ids):
            continue
        key = torch.tensor(seq)
        windows = tokens.unfold(0, n, 1)
        hard = (windows == key[None, :]).all(-1)
        d = (dictionary[windows] - dictionary[key][None]).square().sum((1, 2))
        if not torch.equal(hard, d == 0) or not bool((d[~hard] > cutoff).all()):
            raise ArithmeticError("unseparated entity code")
        u = -1.25 * d / cutoff
        raw = velocity(u, torch.full_like(u, Q0))
        pair = raw[:, None, None].expand(-1, 1, 2)
        msg, _ = transmit(pair)
        # Opposite independent phases, same instant speed and no prior phase.
        smooth = 2 * (quotes_to_coordinates(msg)[:, 0] + 0.5).mean(-1)
        empty[n - 1 :] = empty[n - 1 :] * (1 - smooth)
        hits[n - 1 :] |= hard
    out = 1 - empty.cumprod(0)
    token = hits.int().cumsum(0) > 0
    error = float((out - token.double()).abs().max())
    if error > 1e-8:
        raise ArithmeticError("price gate vs token gate", error)
    return out, token, error


def gates(m, subject, raw, dictionary, theta, clock, where):
    desc = keys(m, subject)
    ids = [m.encode(t) for t in raw]
    width = max(map(len, ids))
    with timer(clock, where + "_physical"):
        seq = [gate(t, desc, dictionary, theta) for t in ids]
    with timer(clock, where + "_tokens"):
        baseline = [
            any(
                t[i : i + len(k)] == list(k)
                for k in desc
                for i in range(len(t) - len(k) + 1)
            )
            for t in ids
        ]
    full = torch.zeros(len(raw), width, dtype=torch.float64)
    for i, (a, b, e) in enumerate(seq):
        assert bool(b[-1]) == baseline[i]
        full[i, : len(a)] = a
    return full, dict(
        exact=[int(q) for q in baseline],
        literal=[int(subject in s) for s in raw],
        error=max(v[2] for v in seq),
        frames=sum(map(len, ids)),
        key_tokens=sum(map(len, desc)),
    )


@torch.no_grad()
def actual(m, raw, base, trigger, v):
    def write(module, args, out):
        u = args[0] @ v[:128] + v[128]
        branch = activate(u, "option2", physical=True)
        return out + (trigger.float() * branch)[..., None] * v[129:]

    cb = m.mlp.register_forward_hook(write)
    try:
        x, _, logits = m.run(raw, last_only=True)
    finally:
        cb.remove()
    assert torch.equal(x, base[0])
    return logits


def trial(m, record, case, raw, dictionary, theta):
    p, subject, _, _, _, paraphrases, neighbors = parts(case)
    dev = [p] + [w + p for w in m.tasks["train_prefixes"]] + m.tasks["dev_preservation"]
    y, t = record["target"], record["old"]
    clock = {}
    with timer(clock, "features"):
        panel = m.run(dev, last_only=True)
    gd, dev_gate = gates(m, subject, dev, dictionary, theta, clock, "train")
    variants = {}
    patch = {}
    for arm in ARMS:
        elapsed = {}
        with timer(elapsed, "write"):
            v, report = solve(m, panel, y, arm)
        if v is None or digest(v) != raw["arms"][arm]["patch"]:
            raise ArithmeticError("different edit")
        with timer(elapsed, "dev"):
            logits = actual(m, dev, panel, gd, v)
        stats = scores(logits, panel[2], y, POS)
        accept = bool(stats["target"] and stats["preserved"] >= 11)
        variants[arm] = dict(clock=elapsed, accept=accept, dev=stats, patch=digest(v))
        patch[arm] = v
    test = [p, *paraphrases, *neighbors]
    frozen = m.run(test, last_only=True)
    gt, test_gate = gates(m, subject, test, dictionary, theta, clock, "test")
    for arm, v in patch.items():
        a = variants[arm]
        with timer(a["clock"], "test"):
            updated = actual(m, test, frozen, gt, v)
        current = measure(updated, frozen[2], y, t, 3)
        old = raw["original"]
        other = raw["arms"][arm]["test"]
        pred = [
            other["pair"][i] if h else old["pair"][i]
            for i, h in enumerate(test_gate["exact"])
        ]
        expect = [
            other["keep"][i] if h else 1 for i, h in enumerate(test_gate["exact"][3:])
        ]
        err = max(abs(x - z) for x, z in zip(pred, current["pair"], strict=True))
        if err > 1e-4 or expect != current["keep"]:
            raise ArithmeticError(("routing", err))
        a.update(test=current, token_pair_error=err)
    return dict(
        id=record["id"],
        clock=clock,
        dev_gate=dev_gate,
        test_gate=test_gate,
        arms=variants,
    )


def run(model, source, results, out):
    torch.set_num_threads(1)
    meta = json.loads(Path("known_cases.json").read_text())
    pool = load(source)
    m = Backbone(model)
    subjects = [parts(pool[r["id"]])[1] for k in ["known", "fresh"] for r in meta[k]]
    clock = {}
    with timer(clock, "setup"):
        dictionary, c = geometry(m, subjects)
    print(c, flush=True)
    for tag in ("known", "fresh"):
        data = json.loads((results / (tag + "_raw.json")).read_text())
        if len(data["rows"]) != len(meta[tag]):
            print("incomplete", tag)
            return
        base = dict(
            name=tag,
            source=array_hash(Path(__file__)),
            selection=array_hash(Path("known_cases.json")),
            raw=array_hash(results / (tag + "_raw.json")),
            geometry=c,
        )
        dest = out / (tag + "_routed.json")
        frame = (
            json.loads(dest.read_text())
            if dest.exists()
            else {**base, "clock": clock, "rows": []}
        )
        if not all(frame[k] == v for k, v in base.items()):
            raise ValueError("input changed")
        for j, (record, before) in enumerate(zip(meta[tag], data["rows"], strict=True)):
            assert record["id"] == before["id"]
            if j < len(frame["rows"]):
                continue
            row = trial(m, record, pool[record["id"]], before, dictionary, c["cutoff"])
            frame["rows"].append(row)
            atomic(dest, frame)
            print(tag, j, row["id"], row["test_gate"]["error"], flush=True)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
