# This file is the second half of a single-device job, see restart_device_package.py.
import math


def make(x):
    # Block diagonal Q, thin blocks per frame. Pooled gram has size (t*d)^2.
    n, t, d = x.shape
    a = x.double().transpose(0, 1).contiguous()
    g = torch.linalg.cholesky(a.transpose(1, 2) @ a)
    eye = torch.eye(d, device=x.device, dtype=torch.double).expand(t, -1, -1)
    right = torch.linalg.solve_triangular(g.transpose(1, 2), eye, upper=True)
    q = a @ right
    z = q.transpose(0, 1).flatten(1) / t**0.5
    gram = z.T @ z
    lam = torch.linalg.eigvalsh(gram)
    levels = {}
    for b in (1.0, 0.1, 0.0):
        l = (1 - b) * gram
        l.diagonal().add_(b)
        mat = torch.linalg.inv(l)
        coeff = (b * b + (1 - b * b) * lam).sqrt() / (b + (1 - b) * lam)
        levels[b] = (mat.float(), float(coeff.max()))
    assert lam.min() > 0 and lam.max() < 1.00001
    return q.float().contiguous(), right.float(), levels, float(lam.min()), float(lam.max())


def synth(x, w):
    return (x.transpose(0, 1) @ w).transpose(0, 1).contiguous()


def code(unit, x, eta):
    if not eta:
        return x / 0.573835
    h = unit(x)
    if eta == 1:
        return h
    return eta * h + ((1 - eta) / 0.573835) * unit.run(h, 2)


def train(unit, q, right, levels, y, b, algo):
    n, t, k = y.shape
    d = q.size(2)
    h, c = levels[b]
    eta = min(1.0, 0.90 / (c * 0.57)) if algo == "guard" else (0.0 if algo == "linear" else 1.0)

    def move(v):
        return (q @ v).transpose(0, 1).contiguous()

    def pull(z):
        return (q.transpose(1, 2) @ z.transpose(0, 1)).reshape(t * d, k)

    def update(r):
        return (h @ r).view(t, d, k)

    def metric(z):
        if b == 1.0:
            return z
        return (1 - b) * z.mean(1, keepdim=True) + b * z

    if algo == "inverse":
        coef = pull(unit.run(y, 2)).view(t, d, k)
    elif algo == "linear":
        coef = 0.573835 * update(pull(metric(y)))
    else:
        coef = q.new_zeros((t, d, k))
        for _ in range(12):
            if algo == "bp":
                u = move(coef).requires_grad_()
                a = unit(u)
                e = metric(a.detach() - y)
                g = torch.autograd.grad(a, u, e)[0]
                coef = coef - 0.23 * update(pull(g))
            else:
                e = code(unit, move(coef), eta) - y
                coef = coef - 0.573835 * update(pull(metric(e)))
    return right @ coef, eta


def score(unit, x, w, eta, truth, ref, y, b, held, test):
    def rel(a, v):
        return float(a.double().norm() / v.double().norm())

    u = code(unit, synth(x, w), eta)
    err = u - y
    measure = (
        b * err.double().square().mean() + (1 - b) * err.mean(1).double().square().mean()
    ).sqrt()
    denom = (b * y.double().square().mean() + (1 - b) * y.mean(1).double().square().mean()).sqrt()
    p = code(unit, synth(held, w), eta)
    a = rel(w - truth, truth)
    stats = dict(
        train=float(measure / denom),
        weight=a,
        dense=rel(u - ref, ref),
        whole=rel(u.mean(1) - ref.mean(1), ref.mean(1)),
        test_full=rel(p - test, test),
        test_mean=rel(p.mean(1) - test.mean(1), test.mean(1)),
    )
    bad = not all(math.isfinite(s) for s in stats.values())
    return dict(diverged=bad or a > 1e4, values=None if bad else stats)


def suite(unit, seed, t, corr, small=False):
    n, d, k = (640, 4, 4) if small else (2048, 4, 16)
    gen = torch.Generator(device=unit.device).manual_seed(seed + t)

    def rand(*size):
        return torch.randn(*size, generator=gen, device=unit.device)

    def inputs(m):
        return (1 - corr) ** 0.5 * rand(m, t, d) + corr**0.5 * rand(m, 1, d)

    x = inputs(n)
    held = inputs(n // 4)
    truth = rand(t, d, k) / d**0.5
    base = unit(synth(x, truth))
    test = unit(synth(held, truth))
    noise = 0.35 * rand(n, t, k)
    pool = base.mean(1, keepdim=True).expand(-1, t, -1).contiguous()
    labels = {"clean": base, "noisy": base + noise, "mean": pool}
    start = sync(unit)
    q, right, levels, lo, hi = make(x)
    prep = sync(unit) - start
    jobs = [(a, 1.0, m) for a in ("clean", "noisy") for m in ("forward", "bp", "inverse")]
    jobs += [("mean", b, m) for b in (0.0, 0.1) for m in ("forward", "bp", "linear")]
    jobs.append(("mean", 0.0, "guard"))
    rng = random.Random(t + seed)
    times = {key: [] for key in jobs}
    answers = {}
    for i in range(2 if small else 4):
        rng.shuffle(jobs)
        for a, b, m in jobs:
            start = sync(unit)
            w, eta = train(unit, q, right, levels, labels[a], b, m)
            dur = sync(unit) - start
            if i:
                times[(a, b, m)].append(dur)
                answers[(a, b, m)] = (w, eta)
    res = []
    for (a, b, m), seconds in times.items():
        w, eta = answers[(a, b, m)]
        assert w.device == x.device
        result = score(unit, x, w, eta, truth, base, labels[a], b, held, test)
        res.append(
            dict(tag=a, beta=b, algo=m, eta=eta, norm=levels[b][1], seconds=seconds, **result)
        )
    print(seed, t, corr, lo, hi, prep, sum(z["diverged"] for z in res), flush=True)
    return dict(
        seed=seed,
        t=t,
        corr=corr,
        lo=lo,
        hi=hi,
        prep=prep,
        n=n,
        d=d,
        k=k,
        device=x.device.type,
        rows=res,
    )


def measure(smoke=False):
    if smoke:
        torch.set_num_threads(1)
    device = torch.device("cpu" if smoke else "cuda:0")
    start = clock()
    torch.zeros(1, device=device)
    if not smoke:
        torch.cuda.synchronize(device)
    unit = Stream(device)
    creation = sync(unit) - start
    checks = check(unit)
    print(creation, checks, flush=True)
    suite(unit, 13, 8, 0.99, True)
    warm = sync(unit) - start - creation
    jobs = [
        (s, t, c)
        for s in ([137] if smoke else [137, 233, 331])
        for t in ([8, 32] if smoke else [8, 32, 128])
        for c in (0.0, 0.99)
    ]
    random.Random(315914).shuffle(jobs)
    results = [suite(unit, s, t, c, smoke) for s, t, c in jobs]
    return dict(
        device="cpu" if smoke else torch.cuda.get_device_name(),
        cuda=torch.version.cuda,
        torch=str(torch.__version__),
        start=creation,
        warm=warm,
        check=checks,
        results=results,
    )


if __name__ == "__main__":
    run = measure()
    with open("pool_device.json", "w") as out:
        json.dump(run, out, separators=(",", ":"), allow_nan=False)
