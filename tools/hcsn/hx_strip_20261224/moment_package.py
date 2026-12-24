"""Render a single-domain sufficient-statistic experiment using the archived data adapter."""

import sys
from pathlib import Path
from span_package import build_span
from fashion_package import build_fashion

# RETENTION
import argparse
from copy import deepcopy
import torch


@torch.no_grad()
def scoring(model, v, u, e, z, proxy=None):
    model.eval()

    def scores(a):
        return torch.cat([model(b) for b in a.split(2048)])

    valid = scores(v).argmax(1)
    out = scores(e)
    if not out.isfinite().all():
        raise ArithmeticError("bad test scores")
    pred = out.argmax(1)

    def counts(p, y):
        return [int(((p == y) & mask).sum()) for mask in (y < 5, y >= 5)]

    r = dict(
        valid=counts(valid, u),
        test=counts(pred, z),
        pred=hashlib.sha256(pred.cpu().numpy().astype("u1").tobytes()).hexdigest(),
    )
    if proxy is not None:
        gap = (out - proxy).abs()
        both = proxy.topk(2, dim=1).values
        certified = both[:, 0] - both[:, 1] > 2 * gap.amax(1)
        flips = pred != proxy.argmax(1)
        assert not (flips & certified).any()
        r.update(
            maximum=float(gap.max()),
            rms=float(gap.square().mean().sqrt()),
            flips=int(flips.sum()),
            separated=int(certified.sum()),
        )
    return r, out


def gradient(model, x, y, seed, epochs):
    model.train()
    opt = torch.optim.AdamW(model.parameters(), lr=0.004, weight_decay=0.01)
    gen = torch.Generator().manual_seed(seed + 333)
    for _ in range(epochs):
        for j in torch.randperm(len(x), generator=gen).to(x.device).split(512):
            opt.zero_grad(set_to_none=True)
            cross_entropy(model(x[j]), y[j]).backward()
            opt.step()
    return model.eval()


def retention(task, source, device, smoke=False, seeds=None):
    torch.set_num_threads(1)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    if smoke:
        rng = np.random.default_rng(12)
        data = [
            v
            for n in (720, 170, 210)
            for v in (rng.integers(0, 256, (n, 28, 28)), np.arange(n) % 10)
        ]
    else:
        data = source()
    values = [
        torch.as_tensor(a, device=device, dtype=torch.long if i % 2 else torch.float32)
        for i, a in enumerate(data)
    ]

    def start():
        sync(device)
        return time.perf_counter()

    # Static kernel preparation, optimizer warmup, and calibration precede timing.
    torch.manual_seed(88)
    t = start()
    node = FastNet(64, True).double().to(device).transport
    zero, J = chart(node)
    _, Jsmall = chart(node, 5e-5)
    base = Compact("boundary", 64, 34).float().to(device)
    warm = deepcopy(base)
    gradient(warm, torch.zeros(16, 8, 64, device=device), values[1][:16], 721, 1)
    setup = start() - t
    t = start()
    for i in (0, 2, 4):
        values[i] = torch.cat([descriptor(q / 255.0) for q in values[i].split(1024)])
    X, Y, v, u, e, z = values
    features = start() - t
    A, B = (X[Y < 5], Y[Y < 5]), (X[Y >= 5], Y[Y >= 5])
    timings = {}
    records = []
    for name, samples in (("old", A), ("new", B), ("all", (X, Y))):
        t = start()
        records.append(moments(*samples))
        timings[name] = start() - t
    left, right, full = records
    merged = left.merge(right)
    err = max(float((p - q).norm() / q.norm()) for p, q in zip(merged, full))
    assert err < 1e-10
    result = []
    for seed in (seeds if seeds is not None else SEEDS_LARGE[: 1 if smoke else 5]):

        def fresh():
            torch.manual_seed(seed)
            return Compact("boundary", 64, 34).float().to(device)

        obs = {}

        def record(key, model, begin, ref=None, **extra):
            elapsed = start() - begin
            report, p = scoring(model, v, u, e, z, ref)
            obs[key] = dict(fit=elapsed, **extra, **report)
            return p

        # The old, new and merged writes see only the summary records.
        for name, rec in (("old", left), ("new", right)):
            t = start()
            proxy = fit_moments(rec, seed)
            model = apply_proxy(fresh(), proxy, (zero, J), 0.02)
            record(name, model, t, error=proxy.residual)
            if name == "old":
                initial = proxy
        t = start()
        proxy = fit_moments(left.merge(right), seed)
        merge_fit = start() - t
        shift = float((proxy.transform - initial.transform).norm() / initial.transform.norm())
        t = start()
        affine = apply_proxy(Compact("affine", 64, 34).float().to(device), proxy)
        ref = record("affine", affine, t, error=proxy.residual)
        backup = fit_moments(full, seed)
        restored = apply_proxy(fresh(), backup, (zero, J), 0.02)
        for gain, tag in ((0.02, "merged"), (0.20, "large")):
            t = start()
            model = apply_proxy(fresh(), proxy, (zero, J), gain)
            logits = record(tag, model, t, ref)
            if tag == "merged":
                other, check = scoring(restored, v, u, e, z)
                observed = float((logits - check).abs().max())
                changed = int((logits.argmax(1) != check.argmax(1)).sum())
            t = start()
            residual = refit_nonlinear(model, X, Y)
            record("replay_" + tag, model, t, ref, error=residual)
        # Warm-start on old then fine-tune on new. Separate independent joint training.
        rounds = 1 if smoke else 6
        t = start()
        previous = gradient(fresh(), *A, seed, rounds)
        record("bp_old", previous, t)
        t = start()
        model = gradient(previous, *B, seed, rounds)
        record("bp_new", model, t)
        t = start()
        model = gradient(fresh(), X, Y, seed, rounds)
        record("bp_joint", model, t)
        row = dict(
            seed=seed,
            merge_fit=merge_fit,
            shift=shift,
            recompute_max=observed,
            recompute_changed=changed,
            scores=obs,
        )
        result.append(row)
        print(task, seed, {k: r["test"] for k, r in obs.items()}, flush=True, file=sys.stderr)
    return dict(
        domain=task,
        dataset="smoke" if smoke else DATA,
        torch=str(torch.__version__),
        device=torch.cuda.get_device_name(0) if device == "cuda" else "cpu",
        cuda=torch.version.cuda,
        n=[[int((a < 5).sum()), int((a >= 5).sum())] for a in (Y, u, z)],
        storage=sum(t.numel() * t.element_size() for t in left),
        setup=setup,
        feature=features,
        moments=timings,
        summary_gap=err,
        condition=float(torch.linalg.cond(J)),
        slope=float(J.diagonal().abs().min()),
        step_gap=float((J - Jsmall).abs().max()),
        results=result,
    )


def main_retention():
    p = argparse.ArgumentParser()
    p.add_argument("--smoke", action="store_true")
    p.add_argument("--cpu", action="store_true")
    p.add_argument("--seed", type=int, choices=SEEDS_LARGE)
    p.add_argument("--out", default="retention.json")
    args = p.parse_args()
    r = retention(
        DOMAIN,
        images,
        "cpu" if args.smoke or args.cpu else "cuda",
        args.smoke,
        [args.seed] if args.seed is not None else None,
    )
    with open(args.out, "w") as f:
        json.dump(r, f, allow_nan=False, separators=(",", ":"))


if __name__ == "__main__" and "DOMAIN" in globals():
    main_retention()


# ASSEMBLY
def build_moment(name):
    if name not in ("digits", "fashion"):
        raise ValueError(name)
    upstream = build_span() if name == "digits" else build_fashion()
    this = Path(__file__).read_text().split("# RETENTION\n", 1)[1].split("# ASSEMBLY\n", 1)[0]
    editor = Path(__file__).with_name("moment_editor.py").read_text()
    result = (
        upstream[: upstream.index("def ridge_features(")]
        + "\nimport sys\nDOMAIN="
        + repr(name)
        + "\n"
        + editor
        + "\n"
        + this
    )
    compile(result, "retention.py", "exec")
    return result


if __name__ == "__main__":
    Path(sys.argv[2]).write_text(build_moment(sys.argv[1]))
