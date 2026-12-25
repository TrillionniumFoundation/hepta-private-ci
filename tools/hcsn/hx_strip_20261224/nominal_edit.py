"""Diagnose temporal readout equivalences and edit speaker-conditional moments."""

from time import process_time as cpu
import argparse
import json
from hashlib import sha256
from pathlib import Path
import numpy as np
import torch
from torch.nn import functional as F
from shd_bench import arrays
import nominal_audio as audio
from nominal_native import calibrated, response

MODELS = ("both_undo50", "both_flow50", "both_ssm", "bp_undo50")
LEVELS = (0.0, 0.25, 1.0, 4.0, 16.0, 64.0)
HIDDEN = (1.0, 4.0, 16.0)
ABLATIONS = {
    "keep": (True, True, False),
    "first": (False, True, False),
    "last": (True, False, False),
    "off": (False, False, False),
    "fold": (True, False, True),
    "early": (False, False, True),
}


def pack(root, split, i):
    _, a, s, _, _, _ = arrays(root)
    if split == "official":
        x, y, e, z, h = audio.features(root, "bands")
    else:
        x, y, e, z, h = audio.folder(root, i)
        take = ~torch.isin(s, h.unique())
        a, s = a[take], s[take]
    assert torch.equal(a, y) and len(s.unique()) == (10 if split == "official" else 8)
    return x, y, s, e, z, h


def load(out, split, i, k):
    record = json.loads((out / f"nominal_audio_{split}_{i}.json").read_text())
    model = audio.model(k.split("_", 1)[1], audio.SEEDS[i])
    model.eval()
    with np.load(out / "nominal_models" / f"{split}_{i}_{k}.npz", allow_pickle=False) as a:
        assert (
            sha256(
                b"".join(n.encode() + b"\0" + a[n].tobytes() for n in sorted(a.files))
            ).hexdigest()
            == record["runs"][k]["model"]
        )
        model.load_state_dict({n: torch.from_numpy(a[n]) for n in a.files})
    return model, record["runs"][k]


def metrics(scores, z, h):
    pred = scores.argmax(-1)
    ok = pred == z
    return dict(
        right=int(ok.sum()),
        speaker=torch.bincount(h[ok], minlength=12).tolist(),
        pred=sha256(pred.byte().numpy().tobytes()).hexdigest(),
        loss=float(F.cross_entropy(scores.double(), z)),
    )


def encode(net, x):
    for layer in net.blocks:
        x = torch.cat([net.stage(layer, u) for u in x.split(256)])
    return x.flatten(1)


def project_weight(weight, transform):
    w = weight.double().reshape(20, 8, 24)
    return torch.einsum("otd,tk->okd", w, transform).reshape(20, -1)


def fold_head(weight):
    _, d, q = response(-0.02, 0.5)
    return project_weight(weight, q @ torch.diag(d.diag().reciprocal()))


def ablate(net, e, z, h, old):
    original = net.head.weight
    start = cpu()
    modified = fold_head(original)
    elapsed = cpu() - start
    change = modified - original.double()
    _, d, q = response(-0.02, 0.5)
    assert torch.allclose(
        project_weight(original, q), project_weight(modified, d), atol=1e-11, rtol=1e-11
    )
    info = {}
    for name, (a, b, c) in ABLATIONS.items():
        start = cpu()
        w = modified.float() if c else original
        preds = []
        for part in e.split(256):
            u = calibrated(net.blocks[0](part), 0.02, 0.5, a)
            v = calibrated(net.blocks[1](u), -0.02, 0.5, b)
            preds.append(F.linear(v.flatten(1), w, net.head.bias))
        s = torch.cat(preds)
        elapsed_eval = cpu() - start
        if name == "keep":
            base = s
        report = metrics(s, z, h)
        info[name] = dict(
            **report,
            query=elapsed_eval,
            error=float((s - base).abs().max()),
            flips=int((s.argmax(-1) != base.argmax(-1)).sum()),
        )
    assert info["keep"]["pred"] == old["pred"]
    return dict(
        edit=elapsed,
        norm=float(change.norm() / original.norm()),
        changed=int((modified.float() != original).sum()),
        items=info,
    )


def groups(y, s):
    k = len(s.unique())
    idx = torch.unique(s, sorted=True, return_inverse=True)[1]
    block = idx * 20 + y
    n = torch.bincount(block, minlength=k * 20)
    if int(n.min()) <= 0:
        raise ValueError("unobserved speaker-class pair")
    target = F.one_hot(y, 20).double()
    return target, block, n.double()


def shifts(z, bundle):
    y, idx, n = bundle
    sums = torch.zeros(len(n), *z.shape[1:], dtype=torch.double)
    sums.index_add_(0, idx, z)
    means = (y.T @ z.flatten(1) / y.sum(0)[:, None]).view(20, *z.shape[1:])
    count = n.view(-1, *([1] * (z.ndim - 1)))
    return (sums / count - means.repeat(len(n) // 20, *([1] * (z.ndim - 1)))) * torch.sqrt(
        count / len(z)
    )


def moments(f, bundle):
    y = bundle[0]
    sd, center = torch.std_mean(f.double(), dim=0, correction=0)
    sd = sd.clamp_min(0.001)
    z = (f.double() - center) / sd
    prior = y.sum(0)
    means = (y.T @ z) / prior[:, None]
    r = z - y @ means
    scatter = r.T @ r / len(z)
    scatter.diagonal().add_(0.0005)
    d = shifts(z, bundle)
    assert torch.linalg.eigvalsh(scatter - d.T @ d).min() > 0.00049
    return sd, center, prior, means, scatter, d


def edit(stats, k):
    sd, center, n, u, m, d = stats
    start = cpu()
    a = torch.cholesky_solve(u.T, torch.linalg.cholesky(m + k * (d.T @ d)))
    w = a / sd[:, None]
    bias = (n / n.sum()).log() - 0.5 * (u * a.T).sum(-1) - center @ w
    elapsed = cpu() - start
    # Reproduce through a second solve in group coordinates. Timed independently.
    start = cpu()
    l = torch.linalg.cholesky(m)
    unedited = torch.cholesky_solve(u.T, l)
    v = torch.cholesky_solve(d.T, l)
    prep = cpu() - start
    start = cpu()
    correction = torch.linalg.solve(torch.eye(len(d), dtype=d.dtype) + k * (d @ v), d @ unedited)
    alternate = unedited - k * v @ correction
    low_rank = cpu() - start
    err = float(abs(a - alternate).max())
    assert err < 1e-7
    return (
        w.T.float(),
        bias.float(),
        dict(
            energy=float((d @ a).square().sum()),
            woodbury_error=err,
            solve=elapsed,
            woodbury=low_rank,
            cache=prep,
        ),
    )


def axes(x, bundle, ridge, gen):
    y = bundle[0]
    n, t, c = x.shape
    # Estimate supervised directions in the speaker-penalized input metric.
    d = shifts(x, bundle).reshape(-1, c)
    m = torch.eye(c, dtype=torch.double) * 1.005 + (ridge / t) * (d.T @ d)
    l = torch.linalg.cholesky(m)
    a = (x.flatten(1).T @ (y - y.mean(0)) / n).reshape(t, c, -1).transpose(0, 1).reshape(c, -1)
    b = torch.linalg.solve_triangular(l, a, upper=False)
    _, e = torch.linalg.eigh(b @ b.T)
    q = e.flip(1)[:, :24]
    q = q * torch.sign(q[q.abs().argmax(0), torch.arange(24)])
    o = torch.linalg.solve_triangular(l.T, q, upper=True)
    en = (q.T @ b).square().sum(1)
    u = o * (0.25 + 0.75 * 24 * en / en.sum()).sqrt()
    frame = torch.linalg.qr(
        torch.randn(24, 24, dtype=torch.double, generator=gen), mode="reduced"
    ).Q.T
    return u @ frame


def write(net, x, bundle, k, both, seed):
    gen = torch.Generator().manual_seed(seed)
    for i, layer in enumerate(net.blocks):
        sd, center = torch.std_mean(x.double(), (0, 1), correction=0)
        sd = sd.clamp_min(0.001)
        m = axes((x.double() - center) / sd, bundle, k if both or not i else 0.0, gen)
        w = m * (0.2 / sd[:, None])
        layer.weight.copy_(w.T)
        layer.bias.copy_(-center @ w)
        x = torch.cat([net.stage(layer, b) for b in x.split(256)])
    return x.flatten(1)


def solve_grid(stats, levels):
    answers = {}
    energy = float("inf")
    for k in levels:
        w, b, r = edit(stats, k)
        assert r["energy"] <= energy + 1e-6
        energy = r["energy"]
        answers[str(k)] = (w, b, r)
    return answers


def score(answers, test, z, h):
    for w, b, r in answers.values():
        r.update(metrics(F.linear(test, w, b), z, h))
    return {k: v[2] for k, v in answers.items()}


@torch.no_grad()
def run(root, out, split, i):
    x, y, s, e, z, h = pack(root, split, i)
    start = cpu()
    lookup = groups(y, s)
    group_time = cpu() - start
    rows = {}
    shifts_by_layer = {}
    for name in MODELS:
        net, prev = load(out, split, i, name)
        net(x[:32])
        start = cpu()
        embeddings = encode(net, x)
        encoded = cpu() - start
        start = cpu()
        stats = moments(embeddings, lookup)
        stats_time = cpu() - start
        answers = solve_grid(stats, LEVELS)
        test = encode(net, e)
        reference = metrics(net.head(test), z, h)
        assert reference["pred"] == prev["pred"]
        head = score(answers, test, z, h)
        if name.startswith("both"):
            assert head["0.0"]["pred"] == reference["pred"]
        result = dict(original=reference, levels=head, encode=encoded, moments=stats_time)
        if name.endswith("undo50"):
            result.update(ablations=ablate(net, e, z, h, prev))
        rows[name] = result
        print(name, reference["right"], [r["right"] for r in head.values()], flush=True)
    for k in (0.0, *HIDDEN):
        for both in ((True,) if k == 0 else (False, True)):
            seed = audio.SEEDS[i]
            start = cpu()
            net = audio.model("undo50", seed)
            f = write(net, x, lookup, k, both, seed)
            write_time = cpu() - start
            start = cpu()
            stats = moments(f, lookup)
            stat_time = cpu() - start
            answers = solve_grid(stats, (0.0, k) if k else (0.0,))
            test = encode(net, e)
            head = score(answers, test, z, h)
            if k == 0:
                assert head["0.0"]["pred"] == rows["both_undo50"]["original"]["pred"]
            tag = ("both" if both else "first") + "_" + str(k)
            shifts_by_layer[tag] = dict(write=write_time, moments=stat_time, levels=head)
            print(tag, [r["right"] for r in head.values()], flush=True)
    doc = dict(index=i, split=split, rows=rows, hidden=shifts_by_layer, group=group_time)
    (out / f"nominal_edit_{split}_{i}.json").write_text(
        json.dumps(doc, allow_nan=False, separators=(",", ":")) + "\n"
    )


if __name__ == "__main__":
    torch.set_num_threads(1)
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("split", choices=("official", "fold"))
    p.add_argument("index", type=int, choices=range(5))
    args = p.parse_args()
    run(args.root, args.out, args.split, args.index)
