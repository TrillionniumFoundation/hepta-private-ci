"""Compare full and reduced training on blind-to-development active and fixed policies."""

import argparse
import json
import time
from pathlib import Path

import certificate
import numpy as np
import share
import short
import torch

import all_views as v

pb = v.pb
w = pb.w
HERE = Path(__file__).resolve().parent


def code():
    return {
        p.name: w.rg.sha(p)
        for p in (
            Path(__file__),
            Path(v.__file__),
            Path(share.__file__),
            Path(short.__file__),
            pb.LOCK,
            pb.PAIRS,
            Path(v.coupled.__file__),
            Path(v.basis.__file__),
        )
    }


def timed(net, frame, d, b, z, fast):
    a = time.process_time()
    state = v.appraise(net, frame, d, b, z, 32, fast)
    c = time.process_time()
    g = v.accumulate(net, frame, d, state, 64, 32, fast)
    return state, g.numpy(), [c - a, time.process_time() - c]


def compare(m, f, d, b, z):
    cases = []
    sampled = np.random.default_rng(375).integers(0, 128, (17, 4))
    indices = (sampled + 128 * np.arange(17)[:, None]).flatten()
    for fast in [False, True]:
        idx = (indices[:, None] * 2 + np.arange(2)).flatten()
        cases.append(
            timed(m, f, {k: a[indices] for k, a in d.items()}, b[idx], z[idx], fast)
        )
    (ref, gra, tref), (now, gb, tnew) = cases

    def diff(x, y):
        return float(np.max(np.abs(x - y)))

    error = {
        "supervision": abs(ref.loss - now.loss),
        "moment": diff(ref.book.moment, now.book.moment),
        "utility": abs(ref.book.price - now.book.price),
        "adjoint": diff(ref.book.derivative, now.book.derivative),
        "quality": diff(ref.quality, now.quality),
        "hard": diff(ref.hard, now.hard),
        "parameters": diff(gra, gb),
    }
    if max(error.values()) > 1e-10:
        raise ArithmeticError(error)
    return {
        "errors": error,
        "full_cpu": tref,
        "reduced_cpu": tnew,
        "count": len(gra),
        "policies_max_abs": diff(ref.book.solution.mix(), now.book.solution.mix()),
    }


def probe(m, f, d, b, z, paired):
    state = v.appraise(m, f, d, b, z)
    book = state.book
    s = book.solution
    recorded = np.array(paired["results"]["means"])
    actual = state.hard.reshape(-1, 2, 4, 4).mean(0)
    error = float(abs(actual - recorded[:, :, :4]).max())
    if error > 1e-12:
        raise ArithmeticError(("parent drift", error))
    j, gap, _ = certificate.bound(s.report(), book.group.tolist(), book.table.tolist())
    if abs(float(j) - book.price) > 1e-12 or gap > 1e-9:
        raise ArithmeticError("certificate")
    sup = v.accumulate(m, f, d, state, 0)
    tot = v.accumulate(m, f, d, state, 64.0)
    neg = tot - sup
    return {
        "full_training_sup": state.loss,
        "soft_J": book.price,
        "hard_text_J": state.hard_price,
        "gain_limit": float(gap),
        "grad": [float(t.norm()) for t in (sup, neg / 64.0, tot)],
        "cos": float(torch.dot(sup, neg) / (sup.norm() * neg.norm())),
        "parent_error": error,
        "expected_trees": s.mix().sum(0).tolist(),
        "terms": [len(s.tickets), s.width],
    }


def run(cache, seed):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    start = code()
    if not seed:
        out = {}
        for s in w.SEEDS:
            records = json.loads((cache / f"view_{s}.json").read_text())
            if records["source"] != start:
                raise ValueError("code drift")
            out.update(records["models"])
        if sorted(out) != sorted(str(a) + k for a, k in w.RUNS):
            raise ValueError("panel")
        with (HERE / "views_v1.json").open("x") as dest:
            dest.write(w.dump({"source": start, "models": out}))
        return
    d, b, z = pb.read(cache)
    link = json.loads(pb.PAIRS.read_text())
    records = {}
    for kind in w.KINDS:
        name = str(seed) + kind
        m, f = v.load_model(cache, d, name)
        record = compare(m, f, d, b, z)
        print(name, record, flush=True)
        pro = probe(m, f, d, b, z, link[kind]["pair"][name]["start"])
        print(name, pro, flush=True)
        records[name] = {**record, **pro}
    if start != code():
        raise ValueError("source")
    with (cache / f"view_{seed}.json").open("x") as dest:
        dest.write(w.dump({"source": start, "models": records}))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("cache", type=Path)
    p.add_argument("seed", type=int, choices=(0, *w.SEEDS))
    run(**vars(p.parse_args()))
