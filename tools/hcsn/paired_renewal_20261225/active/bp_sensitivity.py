"""Factorial check of the one-neuron BP baseline on the original six tasks."""

from pathlib import Path
import sys
import json
from time import process_time, perf_counter
import hashlib

import torch

from vocab_experiment import scores, gradient
from vocab_model import Backbone, digest, DIGESTS, UNIT
from external_suite import atomic


def train(m, raw, train_data, y, strategy):
    x, z, base = train_data
    neg = base[4:].log_softmax(-1)
    toks = [m.encode(a) for a in raw]
    length = max(map(len, toks))
    ids = torch.tensor([s + [0] * (length - len(s)) for s in toks])
    mask = torch.tensor([[1] * len(s) + [0] * (length - len(s)) for s in toks])
    sel = (torch.arange(len(ids)), mask.sum(-1) - 1)
    ix = torch.tensor([UNIT])
    prefix = "gpt_neox.layers.5.mlp."
    names = [
        prefix + n
        for n in ["dense_h_to_4h.weight", "dense_h_to_4h.bias", "dense_4h_to_h.weight"]
    ]
    params = dict(m.net.named_parameters())
    wi, bi, wo = [params[n].detach().clone() for n in names]
    v = (
        m.origin.clone() if strategy == "direct" else torch.zeros_like(m.origin)
    ).requires_grad_()
    opt = torch.optim.Adam([v], lr=0.05)
    hist = []
    t0, c0 = perf_counter(), process_time()
    for j in range(32):
        opt.zero_grad(set_to_none=True)
        vec = v if strategy == "direct" else m.origin + v
        if strategy == "full":
            patch = {
                names[0]: wi.index_copy(0, ix, vec[:128].reshape(1, -1)),
                names[1]: bi.index_copy(0, ix, vec[128:129]),
                names[2]: wo.index_copy(1, ix, vec[129:, None]),
            }
            logits = torch.func.functional_call(
                m.net, patch, (), dict(input_ids=ids, attention_mask=mask)
            ).logits[sel]
        else:
            logits = m.cached(x, z, vec, "gelu")
        lp = logits.log_softmax(-1)
        loss = -lp[:4, y].mean() + (neg.exp() * (neg - lp[4:])).sum(-1).mean()
        loss.backward()
        hist.append(
            (float(loss.detach()), v.grad.detach().clone(), vec.detach().clone())
        )
        opt.step()
        del logits, lp, loss
    out = (v.detach() if strategy == "direct" else m.origin + v.detach()).clone()
    assert torch.equal(m.origin, torch.cat(m.parts)) and torch.isfinite(out).all()
    report = dict(
        wall=perf_counter() - t0,
        cpu=process_time() - c0,
        patch=digest(out),
        loss=[a for a, *_ in hist],
        grad_norm=[float(g.norm()) for _, g, _ in hist],
    )
    return out, hist, report


def drift(a, b):
    def dif(i):
        return [float((x[i] - y[i]).abs().max()) for x, y in zip(a, b, strict=True)]

    return dict(
        grad=dif(1),
        before=dif(2),
        loss=[abs(x[0] - y[0]) for x, y in zip(a, b, strict=True)],
    )


def run(folder, dest):
    torch.set_num_threads(1)
    torch.manual_seed(20261225)
    m = Backbone(folder)
    old = json.loads(Path("vocab_trial.json").read_text())
    payload = dict(
        inputs=DIGESTS,
        source=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        torch=str(torch.__version__),
        rows=[],
    )
    for i, item in enumerate(m.tasks["tasks"]):
        row = dict(task=item["id"], arms={}, drift={})
        dev, y = m.panel(item, "dev")
        pending = {}
        for which in ("eager", "sdpa"):
            m.net.set_attn_implementation(which)
            assert m.net.config._attn_implementation == which
            data = m.run(dev)
            for name in ("direct", "delta", "full"):
                tag = which + "_" + name
                w, h, meta = train(m, dev, data, y, name)
                pending[tag] = (w, h)
                if name == "direct":
                    ref, _ = gradient(m, data, y)
                    assert torch.equal(ref, w)
                    if which == "eager":
                        assert meta["patch"] == old["rows"][i]["arms"]["bp"]["patch"]
                actual = m.run(dev, w)[-1]
                meta["dev"] = scores(actual, data[-1], y, 4)
                meta["eligible"] = (
                    meta["dev"]["target"] and meta["dev"]["preserved"] >= 11
                )
                meta["error"] = float(
                    (actual - m.cached(*data[:2], w, "gelu")).abs().max()
                )
                assert meta["error"] < 1e-4
                row["arms"][tag] = meta
                print(
                    i,
                    tag,
                    meta["eligible"],
                    meta["dev"]["preserved"],
                    round(meta["cpu"], 3),
                    flush=True,
                )
        for left, right in (
            ("eager_direct", "eager_delta"),
            ("eager_delta", "eager_full"),
            ("sdpa_direct", "sdpa_delta"),
            ("sdpa_delta", "sdpa_full"),
            ("eager_full", "sdpa_full"),
        ):
            a, b = pending[left], pending[right]
            row["drift"][left + "-" + right] = dict(
                **drift(a[1], b[1]), end_l2=float((a[0] - b[0]).double().norm())
            )
        test, yy = m.panel(item, "test")
        assert yy == y
        for which in ("eager", "sdpa"):
            m.net.set_attn_implementation(which)
            base = m.run(test)[-1]
            for name in ("direct", "delta", "full"):
                tag = which + "_" + name
                actual = m.run(test, pending[tag][0])[-1]
                row["arms"][tag]["test"] = scores(actual, base, y, 5)
        payload["rows"].append(row)
        atomic(dest, payload)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
