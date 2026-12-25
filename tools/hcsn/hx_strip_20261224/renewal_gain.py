"""Fast supervised edits of both affine maps and the event-conditioned discriminant."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
from time import process_time as cpu
import numpy as np
import torch
from torch.nn.functional import one_hot
import renewal_audio as a
import renewal_reload as r

# (gain, bias, set each channel RMS separately)
FIRST = (
    (0.05, 0.25, False),
    (0.1, 0.25, False),
    (0.2, 0.25, False),
    (0.2, 0.65, False),
    (0.24, 0.25, True),
)
LAST = (
    (0.2, 0.25, False),
    (0.4, 0.25, False),
    (0.8, 0.25, False),
    (0.4, 0.0, False),
    (0.62, 0.05, True),
    (0.9, 0.0, True),
)
FIXED = (FIRST[1], LAST[1])
RMS = (FIRST[-1], LAST[-2])
TAGS = ("direct25", "direct65", "bp25", "bp65", "fixed", "rms", "choice")
HEADS = ("original", "lda", "instant", "diag", "time", "moment", "draw", "ridge")
DRAWS = {0: 1, 4: 12, 32: 3, 256: 3}


def lda(stats, prior, noise, reg=5.0e-4):
    _, gram, cross = stats
    means = cross.T / prior[:, None]
    Z = gram - cross @ means + noise
    Z.diagonal().add_(reg)
    W = torch.cholesky_solve(means.T, torch.linalg.cholesky(Z))
    err = float((Z @ W - means.T).abs().max())
    assert err < 1.0e-8
    b = prior.log() - 0.5 * (means * W.T).sum(1)
    return W, b


def fast(v, n):
    # First innovation only, ignoring persistence of previous deviations.
    b = ready = torch.full_like(v[:, 0], 0.5)
    feats = []
    variance = []
    for u in v.unbind(1):
        s, f = a.charge(a.BIAS - u - a.g * b)
        t = ready * f
        b, ready = 0.25 * b + s + a.c * t, 0.5 + 0.5 * ready - t
        feats.append(a.signal(b))
        variance.append((6 * a.c) ** 2 / n * (t * (1 - f)).mean(0))
    return torch.stack(feats, 1).flatten(1), torch.cat(variance)


def center(features, Y):
    sd, m = torch.std_mean(features, dim=0, correction=0)
    sd = sd.clamp_min(0.001)
    return a.stats((features - m) / sd, Y), m, sd


def direction(x, Y, gen):
    from program_flow import _axes

    sd, avg = torch.std_mean(x.double(), (0, 1), correction=0)
    sd = sd.clamp_min(0.001)
    w, _ = _axes(
        (x.double() - avg) / sd, Y - Y.mean(0), 24, 0.005, gen, importance=0.75, whitening=0.0
    )
    return w, sd, avg


def edit(net, j, x, axes, config):
    gain, bias, norm = config
    w, sd, avg = axes
    v = w * (gain / sd[:, None])
    if norm:
        rms = ((x.double() - avg) @ v).std((0, 1), correction=0)
        v = v * (gain / rms.clamp_min(1e-5))
    net.blocks[j].weight.copy_(v.T)
    net.blocks[j].bias.copy_(-avg @ v + bias - net.offset)


def create(x, Y, seed, pair):
    net = a.Encoder(seed, pair[0][1])
    gen = torch.Generator().manual_seed(seed)
    edit(net, 0, x, direction(x, Y, gen), pair[0])
    hidden = net.stage(net.blocks[0], x)
    edit(net, 1, hidden, direction(hidden, Y, gen), pair[1])
    return net.eval(), (net.blocks[1](hidden) + net.offset).double()


def candidate(v, Y, n=4):
    feat, var = fast(v, n)
    std, mean, sd = center(feat, Y)
    return a.convert(lda(std, Y.mean(0), (var / sd.square()).diag()), mean, sd)


def select(x, y, s, seed):
    start = cpu()
    who = s.unique(sorted=True)[-2:]
    mask = torch.isin(s, who)
    tr, hold = x[~mask], x[mask]
    Y = one_hot(y[~mask], 20).double()
    assert Y.sum(0).min() > 0
    gen = torch.Generator().manual_seed(seed)
    shared = direction(tr, Y, gen)
    state = gen.get_state()
    rows = []
    for first in FIRST:
        net = a.Encoder(seed, first[1])
        edit(net, 0, tr, shared, first)
        hidden = net.stage(net.blocks[0], tr)
        verify = net.stage(net.blocks[0], hold)
        gen.set_state(state)
        axes = direction(hidden, Y, gen)
        for last in LAST:
            edit(net, 1, hidden, axes, last)
            W, b = candidate((net.blocks[1](hidden) + net.offset).double(), Y)
            test = (net.blocks[1](verify) + net.offset).double()
            rng = torch.Generator().manual_seed(227 * seed + 73)
            correct = []
            for _ in range(2):
                z = a.sample(a.terms(test), 4, rng)
                good = (z @ W + b).argmax(1) == y[mask]
                correct.append([int(good[s[mask] == v].sum()) for v in who])
            rows.append(correct)
    count = torch.tensor([int((s == v).sum()) for v in who])
    score = (torch.tensor(rows).double() / count).mean((1, 2))
    index = int(score.argmax())
    return (FIRST[index // len(LAST)], LAST[index % len(LAST)]), dict(
        who=who.tolist(), count=count.tolist(), hit=rows, choice=index, cpu=cpu() - start
    )


def heads(net, v, Y, seed, old):
    start = cpu()
    X, instant = fast(v, 4)
    S, m, sd = center(X, Y)
    prior = Y.mean(0)
    V = (instant / sd.square()).diag()
    basic = lda(S, prior, V)
    t0 = cpu() - start
    start = cpu()
    empty = torch.zeros_like(V)
    plain = lda(S, prior, empty)
    if old:
        original = (net.head.weight.double().T, net.head.bias.double())
    else:
        k, t = a.convert(plain, m, sd)
        net.head.weight.copy_(k.T)
        net.head.bias.copy_(t)
        original = net.head.weight.double().T, net.head.bias.double()
    t1 = cpu() - start
    start = cpu()
    Z, C, margin = a.moments(v, 4)
    C = C / sd[:, None] / sd[None, :]
    T = a.stats((Z - m) / sd, Y)
    moment = lda(T, prior, C)
    t2 = cpu() - start
    start = cpu()
    drawn = a.sample(a.terms(v), 4, torch.Generator().manual_seed(203 * seed + 4))
    empirical = lda(a.stats((drawn - m) / sd, Y), prior, empty)
    t3 = cpu() - start
    diag = lda(S, prior, C.diagonal().diag())
    temporal = lda(S, prior, C)
    ridge = a.solve(T, prior, C)
    bank = [plain, basic, diag, temporal, moment, empirical, ridge]
    pairs = [original] + [a.convert(t, m, sd) for t in bank]
    W, b = a.joint(pairs)
    return (
        torch.cat([W, b[:, None, :]], 1),
        [t0, t1, t2, t3],
        [
            float(v.mean()),
            float(v.std()),
            float((margin.abs() < 0.1).double().mean()),
            float(V.trace()),
            float(C.trace()),
        ],
    )


def test(weights, v, z, h, seed):
    W, b = weights[:, :-1], weights[:, -1]
    results = []
    for n, reps in DRAWS.items():
        preds = []
        for j in range(reps):
            if not n:
                X = a.path(v).flatten(1)
            else:
                gen = torch.Generator().manual_seed(53100 + 311 * seed + 100000 * n + j)
                X = a.sample(a.terms(v), n, gen)
            score = torch.einsum("nd,kdc->knc", X, W) + b[:, None, :]
            assert bool(score.isfinite().all())
            preds.append(score.argmax(2))
        pred = torch.stack(preds)
        hit = pred == z
        person = hit.sum(0).double() @ one_hot(h.long(), 12).double()
        results.append(
            dict(
                n=n,
                hit=hit.sum(2).tolist(),
                person=person.long().tolist(),
                pred=a.fingerprint(pred.byte()),
            )
        )
    return results


def digest(state):
    return sha256(b"".join(k.encode() + state[k].tobytes() for k in sorted(state))).hexdigest()


def restore(file, report):
    net = a.Encoder(report["seed"], report["offset"])
    with np.load(file, allow_pickle=False) as raw:
        assert digest(raw) == report["digest"]
        W = torch.from_numpy(raw["heads"])
        net.load_state_dict({k: torch.from_numpy(raw[k]) for k in raw.files if k != "heads"})
    assert W.shape == (len(HEADS), 193, 20)
    return net.eval(), W


@torch.no_grad()
def train(root, cache, records, out, split, i):
    from nominal_edit import pack

    x, y, s, e, z, h = pack(root, split, i)
    models = [item for item in r.load_rows(records, i) if item["split"] == split]
    seed = models[0]["seed"]
    Y = one_hot(y, 20).double()
    choice, search = select(x, y, s, seed)
    result = dict(
        split=split,
        index=i,
        train=len(x),
        test=len(e),
        count=torch.bincount(h.long(), minlength=12).tolist(),
        search=search,
        rows=[],
    )
    for k, label in enumerate(TAGS):
        if k < 4:
            old = next(t for t in models if t["method"] + str(round(t["bias"] * 100)) == label)
            net = r.restore(old, cache)
            start = cpu()
            v = net.last_input(x).double()
            assert a.fingerprint(v) == old["drive"]
            elapsed = cpu() - start
            config = None
        else:
            old = None
            config = [FIXED, RMS, choice][k - 4]
            start = cpu()
            net, v = create(x, Y, seed, config)
            elapsed = cpu() - start
            assert torch.equal(v, net.last_input(x).double())
        w, clock, detail = heads(net, v, Y, seed, old)
        state = {k: t.numpy() for k, t in net.state_dict().items()}
        state["heads"] = w.numpy()
        name = f"{split}_{i}_{label}"
        output = out / (name + ".npz")
        np.savez(output, **state)
        item = dict(
            tag=label,
            seed=seed,
            config=config,
            offset=net.offset,
            model=name,
            digest=digest(state),
            drive=a.fingerprint(v),
            project=elapsed,
            prior=old["fit"] if old else 0.0,
            clock=clock,
            stats=detail,
        )
        replay, w2 = restore(output, item)
        assert torch.equal(w, w2) and torch.equal(replay.last_input(x).double(), v)
        result["rows"].append(item)
    # Delay every outer score until all parameters are committed on disk.
    for item in result["rows"]:
        net, W = restore(out / (item["model"] + ".npz"), item)
        v = net.last_input(e).double()
        item["test"] = test(W, v, z, h, seed)
        print(item["model"], np.mean(item["test"][1]["hit"], axis=0).round(2).tolist(), flush=True)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for name in ("root", "cache", "records", "output"):
        p.add_argument(name, type=Path)
    p.add_argument("index", nargs="+", type=int)
    args = p.parse_args()
    torch.set_num_threads(1)
    args.output.mkdir(exist_ok=True, parents=True)
    with torch.no_grad():
        u = torch.randn(256, 8, 70, generator=torch.Generator().manual_seed(19))
        Y = one_hot(torch.arange(256) % 20, 20).double()
        net, v = create(u, Y, 11, FIXED)
        heads(net, v, Y, 11, None)
        for i in args.index:
            doc = [
                train(args.root, args.cache, args.records, args.output, mode, i)
                for mode in ("official", "fold")
            ]
            (args.output / f"renewal_gain_{i}.json").write_text(
                json.dumps(doc, separators=(",", ":"), allow_nan=False) + "\n"
            )
