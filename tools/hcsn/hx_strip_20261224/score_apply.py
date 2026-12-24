"""Matched-regularization conversion, projected edits and the shifted-penalty control."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
from time import process_time as tick
import torch
from torch.nn.functional import linear

from score_edit import collect, edit
from score_select import choose
from shd_bench import SEEDS, model
from speech_projection import geometry, head
from progress_bench import features


def fit_double(x, Y, r, within):
    sd, center = torch.std_mean(x.double(), 0, correction=0)
    sd = sd.clamp_min(1e-3)
    H = (x - center) / sd
    p = Y.mean(0)
    if within:
        M = (Y.T @ H) / Y.sum(0)[:, None]
        rhs = M.T
        A = H - Y @ M
    else:
        rhs = H.T @ (Y - p) / len(x)
        A = H
    S = A.T @ A / len(x)
    S.diagonal().add_(r)
    W = torch.cholesky_solve(rhs, torch.linalg.cholesky(S))
    b = p.log() - 0.5 * (M * W.T).sum(1) if within else p
    coef = W / sd[:, None]
    return coef.T, b - center @ coef


def details(q, ref, n, z, h):
    assert q.shape == ref.shape == (n + len(z), 20) and q.isfinite().all()
    same = q.argmax(1) == ref.argmax(1)
    pred = q[n:].argmax(1)
    ok = pred == z
    return dict(
        train_error=float((q[:n] - ref[:n]).abs().max()),
        test_error=float((q[n:] - ref[n:]).abs().max()),
        train_flips=int((~same[:n]).sum()),
        test_flips=int((~same[n:]).sum()),
        pred=sha256(pred.byte().numpy().tobytes()).hexdigest(),
        correct=int(ok.sum()),
        speakers=torch.bincount(h[ok], minlength=12).tolist(),
    )


def reevaluate(a, H, Y, y, net, index, r, choice, z, h, seed):
    def train(within):
        start = tick()
        w, b = fit_double(a, Y, r, within)
        cost = tick() - start
        head(net, a, Y, index + (3 if within else 0))
        assert torch.equal(net.head.weight, w.float()) and torch.equal(net.head.bias, b.float())
        return (w, b), cost

    (W, b), ridge_cpu = train(False)
    (U, c), lda_cpu = train(True)
    n = len(a)
    ref = linear(H.double(), U, c)
    scores = linear(H.double(), W, b)
    fp_scores = linear(H, W.float(), b.float())
    target = linear(H, U.float(), c.float())
    start = tick()
    saved = collect(fp_scores[:n], y)
    collection = tick() - start
    cpu = []
    for _ in range(31):
        start = tick()
        decoded = edit(saved)
        weight, bias = decoded.fold(W.float(), b.float())
        out = weight.float(), bias.float()
        cpu.append(tick() - start)
    exact = edit(collect(scores[:n], y))
    small = edit(saved.float())
    Xw, Xb = exact.fold(W, b)
    assert max((Xw - U).abs().max(), (Xb - c).abs().max()) < 1e-7
    for x, q in ((scores, exact.ridge_gap), (ref, exact.lda_gap)):
        gap = x[torch.arange(n), y].mean() - x[:n].mean()
        assert abs(q - gap) < 1e-9
    hist = dict(
        ridge=fp_scores,
        lda=target,
        exact=exact.apply(scores),
        post=decoded.apply(fp_scores),
        f32=small.apply(fp_scores),
        fold=linear(H, *out),
        selected=decoded.mix(choice / 10).apply(fp_scores),
    )
    row = dict(
        seed=seed,
        r=r,
        ridge_cpu=ridge_cpu,
        lda_cpu=lda_cpu,
        collect=collection,
        edit=median(cpu),
        condition=float(torch.linalg.cond(decoded.transform)),
        coefficient_error=float((Xw - U).abs().max()),
        bias_error=float((Xb - c).abs().max()),
        predictions={name: details(q, ref, n, z, h) for name, q in hist.items()},
    )
    if seed == 11 and index == 0:
        row["packet"] = saved.tolist()
    return row, hist["post"], ref


@torch.no_grad()
def benchmark(root):
    import chart_device as m

    torch.set_num_threads(1)
    frozen = json.loads(Path("score_rule.json").read_bytes())
    assert choose(frozen["folds"]) == frozen["rule"]
    choice = frozen["rule"]["choice"]
    x, y, e, z, h = features(root, "bands")
    base = m.Learnable(70).float()
    old = [r for c in "abc" for r in json.loads(Path(f"vtest_{c}.json").read_bytes())]
    results = []
    for seed, original in zip(SEEDS, old, strict=True):
        net = model(base, m, "hcsn", seed)
        start = tick()
        A, Y = geometry(net, m, x, y, seed, 0)
        feature_time = tick() - start
        a = A.flatten(1)
        test = torch.cat([net.encode(v) for v in e.split(256)])
        H = torch.cat([a, test])

        def run(index, r):
            return reevaluate(a, H, Y, y, net, index, r, choice, z, h, seed)

        standard, post, _ = run(0, 0.005)
        changed, _, other = run(2, 0.0005)
        cross = details(post, other, len(y), z, h)
        for name, rec in (
            ("original", standard["predictions"]["ridge"]),
            ("selected", changed["predictions"]["lda"]),
        ):
            assert all(original[name][k] == rec[k] for k in ("pred", "correct", "speakers"))
        results.append(
            dict(seed=seed, feature=feature_time, standard=standard, changed=changed, cross=cross)
        )
    return results


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    print(json.dumps(benchmark(p.parse_args().root), allow_nan=False, separators=(",", ":")))
