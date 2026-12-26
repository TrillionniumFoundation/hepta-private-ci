"""Frozen six-task Pythia panel. Actual edits, all competitors and protected prompts."""

import hashlib
import json
from pathlib import Path
import sys
import torch
from torch.optim.adam import adam
from vocab_math import activate, separate, bound, POS
from vocab_model import Backbone, digest, timer, DIGESTS

ARMS = ["gelu", "option", "bp"]


def scores(logits, old, y, n):
    p = logits[:n]
    rivals = p.clone()
    rivals[:, y] = -torch.inf
    margin = p[:, y] - rivals.max(-1).values
    a, b = [t[n:].double().log_softmax(-1) for t in (old, logits)]
    keep = a.argmax(-1) == b.argmax(-1)
    return dict(
        target=bool(margin[0] > 0),
        margins=margin.tolist(),
        prefix=int((margin[1:] > 0).sum()),
        preserved=int(keep.sum()),
        old=len(a),
        kl=float((a.exp() * (a - b)).sum(-1).mean()),
        top=p.argmax(-1).tolist(),
        keep=keep.int().tolist(),
    )


def direct(m, train, y, method):
    x, z, _ = train
    incoming, readin = separate(x)
    u = x[:POS] @ incoming[:-1] + incoming[-1]
    h = activate(u, method)
    output, ray = bound(
        m.head.weight, m.norm.weight, m.norm.bias, y, z[:POS], h, epsilon=m.norm.eps
    )
    meta = dict(separator=readin, ray=ray, first_response=h.tolist(), backward=0)
    if output is None:
        return None, meta
    return torch.cat((incoming, output)), meta


def gradient(m, train, y):
    x, z, base = train
    bp = m.origin.clone().requires_grad_()
    left = base[POS:].log_softmax(-1)
    a, b, t = torch.zeros_like(bp), torch.zeros_like(bp), torch.tensor(0.0)
    history = []
    for _ in range(32):
        bp.grad = None
        lp = m.cached(x, z, bp, "gelu").log_softmax(-1)
        loss = -lp[:POS, y].mean() + (left.exp() * (left - lp[POS:])).sum(-1).mean()
        loss.backward()
        history.append(float(loss.detach()))
        with torch.no_grad():
            adam(
                [bp],
                [bp.grad],
                [a],
                [b],
                [],
                [t],
                amsgrad=False,
                beta1=0.9,
                beta2=0.999,
                lr=0.05,
                weight_decay=0.0,
                eps=1.0e-8,
                maximize=False,
            )
    return bp.detach(), dict(loss=history, backward=len(history))


@torch.no_grad()
def check(m, panel, data, y, v, method, n, clock, split):
    x, z, old = data
    with timer(clock, split + "_cached"):
        cached = m.cached(x, z, v, method)
    with timer(clock, split + "_full"):
        inp, _, actual = m.run(panel, v, method)
    error = float((actual - cached).abs().max())
    if not torch.equal(x, inp) or error > 1e-4:
        raise ArithmeticError("cached vs actual", error)
    r = scores(actual, old, y, n)
    r.update(
        max_cache_error=error,
        cache_agreement=int((cached.argmax(-1) == actual.argmax(-1)).sum()),
    )
    return r


def one(m, item, order, writer=direct):
    clock = {}
    before = m.calls
    train_text, y = m.panel(item, "dev")
    with timer(clock, "train_cache"):
        train = m.run(train_text)
    x, z, base = train
    cache_error = float((m.cached(x, z, m.origin, "gelu") - base).abs().max())
    assert cache_error < 1e-4 and len(x) == 16
    row = dict(
        task=item["id"],
        target_id=y,
        base=scores(base, base, y, POS),
        clock=clock,
        original_cache_error=cache_error,
        arms={},
    )
    weights = {}
    for method in order:
        duration = {}
        with timer(duration, "construct"):
            if method == "bp":
                v, meta = gradient(m, train, y)
            else:
                v, meta = writer(m, train, y, method)
        failed = v is None
        if failed:
            v = m.origin
        actual = "gelu" if failed else method
        dev = check(m, train_text, train, y, v, actual, POS, duration, "dev")
        allowed = bool(
            not failed and dev["target"] and dev["preserved"] / dev["old"] >= 0.90
        )
        delta = v - m.origin
        row["arms"][method] = dict(
            clock=duration,
            meta=meta,
            failed=failed,
            dev=dev,
            accept=allowed,
            delta_l2=float(delta.double().norm()),
            changed=int(delta.count_nonzero()),
            patch=digest(v),
        )
        weights[method] = (v, actual)
    # All patches and eligibility decisions are frozen before the testing inputs are read.
    cases, tag = m.panel(item, "test")
    assert tag == y
    with timer(clock, "test_cache"):
        test = m.run(cases)
    row["original"] = scores(test[2], test[2], y, 5)
    for method, (v, actual) in weights.items():
        a = row["arms"][method]
        a["test"] = check(m, cases, test, y, v, actual, 5, a["clock"], "test")
    row["full_calls"] = m.calls - before
    return row


def run(directory, dest, arms=ARMS, writer=direct):
    torch.set_num_threads(1)
    torch.manual_seed(20261225)
    clock = {}
    with timer(clock, "load"):
        m = Backbone(directory)
    rows = []
    for i, item in enumerate(m.tasks["tasks"]):
        order = arms[i % len(arms) :] + arms[: i % len(arms)]
        r = one(m, item, order, writer)
        rows.append(r)
        print(
            r["task"],
            round(r["base"]["margins"][0], 5),
            [
                (
                    k,
                    a["failed"],
                    a["accept"],
                    a["test"]["prefix"],
                    a["test"]["preserved"],
                    round(a["test"]["kl"], 5),
                    round(a["clock"]["construct"]["cpu"], 3),
                )
                for k, a in r["arms"].items()
            ],
            flush=True,
        )
        result = dict(
            inputs=DIGESTS,
            torch=str(torch.__version__),
            clock=clock,
            rows=rows,
            original=digest(m.origin),
            parameters=m.net.num_parameters(),
            calls=m.calls,
            source=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        )
        tmp = dest.with_suffix(".incomplete")
        tmp.write_text(
            json.dumps(result, allow_nan=False, separators=(",", ":")) + "\n"
        )
        tmp.replace(dest)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]))
