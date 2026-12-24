"""Fit only on 56 people, select on 8, then serialize aggregate diagnostics."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import time
import torch
from torch import nn
from torch.nn.functional import normalize
from retrieval import Tower, canonical, device, embed, inputs, measure, scores, write


@torch.no_grad()
def prefix(mode, x, params):
    op = (
        None
        if mode == "raw"
        else nn.Tanh() if mode == "tanh" else device.FastNet(8, True).transport.double()
    )
    net = nn.ModuleList([Tower(op), Tower(op)])
    x = [a.double() for a in x]
    history = []
    if op is not None:
        eta, gain = params
        for _ in range(2):
            w, _, meta = canonical(x, 24, True, eta)
            x = [t.append(a, gain * m, False) for t, a, m in zip(net, x, w, strict=True)]
            history.append(meta)
    return net, [a.flatten(2) for a in x], history


def encode_hidden(net, x):
    out = []
    for fn, z in zip(net, x, strict=True):
        z = z.double()
        for layer in fn.layers:
            z = fn.activate(layer(z))
        out.append(z.flatten(2))
    return out


def summary(a, b):
    c = a @ b.transpose(1, 2)
    h = scores(c) + scores(c.transpose(1, 2))
    rank = torch.arange(1, 7)
    # Scaled tie counts under a common denominator, independent of float comparisons.
    return [round(float(h[:, 0].sum() * 60)), round(float((h / rank).sum() * 3600))]


@torch.no_grad()
def select(mode, x, v):
    best = None
    trials = []
    for hidden in ([None] if mode == "raw" else [[1, 0.2], [1, 0.65], [0, 0.65]]):
        net, h, _ = prefix(mode, x, hidden)
        query = encode_hidden(net, v)
        for eta in [0, 1]:
            for ridge in [0.01, 0.1, 1.0, 10.0]:
                w, s, _ = canonical(h, 16, True, eta, ridge)
                z = [
                    (t - a.flatten(0, 1).mean(0)) @ (m * s.sqrt())
                    for t, a, m in zip(query, h, w, strict=True)
                ]
                for k in [2, 4, 8, 16]:
                    value = summary(*(normalize(t[..., :k], dim=2) for t in z))
                    key = [hidden, eta, ridge, k]
                    trials.append([key, value])
                    if best is None or value > best[1]:
                        best = [key, value]
    return best, trials


@torch.no_grad()
def fit(mode, x, key):
    hidden, eta, ridge, k = key
    net, h, history = prefix(mode, x, hidden)
    w, s, meta = canonical(h, 16, True, eta, ridge)
    history.append(meta)
    for fn, a, m in zip(net, h, w, strict=True):
        fn.append(a, m[:, :k] * s[:k].sqrt(), True)
    return net.eval(), dict(weights=sum(p.numel() for p in net.parameters()), canonical=history)


def fingerprint(net):
    h = sha256()
    for p in net.parameters():
        h.update(p.detach().numpy().tobytes())
    return h.hexdigest()


def run(mode):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    x, g, u, source = inputs()
    train = [a[g == 0] for a in x]
    validation = [a[g == 1] for a in x]
    # Prove the default candidate recovers the preselection observations.
    net, info = write(train, mode)
    old = json.loads(Path(__file__).with_name("retrieval.jsonl").read_text().splitlines()[0])[
        "results"
    ][mode]
    assert old["panels"] == measure(net, x, g, u, False)
    default = [None if mode == "raw" else [0, 0.65], 0, 0.1, 16]
    assert fingerprint(net) == fingerprint(fit(mode, train, default)[0])
    t = time.process_time()
    (key, value), trials = select(mode, train, validation)
    search = time.process_time() - t
    t = time.process_time()
    net, meta = fit(mode, train, key)
    solve = time.process_time() - t
    with torch.no_grad():
        assert value == summary(
            *(embed(f, z.double()) for f, z in zip(net, validation, strict=True))
        )
    panels = measure(net, x, g, u, False)
    return dict(
        mode=mode,
        source=source,
        search=search,
        solve=solve,
        trials=trials,
        choice=key,
        valid=value,
        fingerprint=fingerprint(net),
        panels=panels,
        **meta
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["direct", "raw", "tanh"])
    print(json.dumps(run(p.parse_args().mode), allow_nan=False))
