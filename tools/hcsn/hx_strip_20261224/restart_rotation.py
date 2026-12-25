def fixed(unit):
    h = torch.tensor([[1.0, 1.0], [1.0, -1.0]], device=unit.device)
    j = torch.tensor([[0.0, -1.0], [1.0, 0.0]], device=unit.device)
    a = torch.kron(h, h)
    b = 0.36 * torch.eye(4, device=unit.device) + 4.0 * 34.0**0.5 / 25.0 * torch.kron(
        torch.eye(2, device=unit.device), j
    )
    return a, b


def design(unit, t=128):
    a, b = fixed(unit)
    x = a.expand(t, 4, t, 4, 4).clone()
    i = torch.arange(t, device=unit.device)
    x[i, :, i] = b @ a
    return x.transpose(2, 3).contiguous().view(t * 16, t, 4)


def matrix(u, a):
    return (a @ u.transpose(0, 1)).transpose(0, 1).contiguous()


def solved(unit, label, a, b, kind):
    t = label.shape[0] // 16
    k = label.size(-1)
    mid = label.view(t, 4, 4, k).mean(1).transpose(0, 1).contiguous()
    if kind == "scan":
        u = unit.run(mid, 4)
    else:
        iters = {"raw": 1, "iter5": 5, "iter12": 12}[kind]

        def recover(x):
            return unit.run(x.reshape(-1, 1, k), 2).view_as(x)

        v = recover(mid)
        u = matrix(v, b.T)
        for _ in range(1, iters):
            carry = recover(unit(u)) - u
            u = matrix(v - carry, b.T)
    return (a.T @ u.transpose(0, 1)) * 0.25


def sensitivity(unit):
    # Compare the fused path to independent dense teacher and parallel reconstructions.
    a, b = fixed(unit)
    g = torch.Generator(device=unit.device).manual_seed(31279)

    def rnd(*shape):
        return torch.randn(*shape, device=unit.device, generator=g)

    metrics = []
    for t in (1, 7, 32, 128):
        x = design(unit, t)
        for amplitude in (0.1, 1.0, 16.0):
            w = rnd(t, 4, 17) * amplitude * 0.5
            u = (a @ w).transpose(0, 1).contiguous()
            m = unit.run(u, 5)
            p = unit(synth(x, w)).reshape(t, 4, 4, t, 17)
            i = torch.arange(t, device=x.device)
            labels = p[i, :, :, i].contiguous().view(-1, 17)
            ref = labels.view(t, 4, 4, 17)[:, 0].transpose(0, 1)
            y = labels + rnd(*labels.shape) * 0.35
            exact = solved(unit, y, a, b, "scan")
            check = solved(unit, y, a, b, "iter12")
            clean = unit.run(m, 4)
            test = lambda v: float(v.abs().max()) / max(1.0, amplitude)
            metrics.append(
                dict(
                    t=t,
                    amplitude=amplitude,
                    teacher=test(ref - m),
                    inverse=test(u - clean),
                    parallel=test(check - exact),
                )
            )
    assert max(a[k] for a in metrics for k in ("teacher", "inverse", "parallel")) < 1.0e-4
    return metrics


def compare_rotation(unit, seed, noise, t=128, k=16, steps=12):
    n = 16 * t
    x = design(unit, t)
    a, b = fixed(unit)
    rng = torch.Generator(device=unit.device).manual_seed(seed)

    def rnd(*shape):
        return torch.randn(*shape, device=unit.device, generator=rng)

    truth = rnd(t, 4, k) * 0.5
    value = unit(synth(x, truth))
    obs = value + 0.35 * rnd(*value.shape) if noise else value
    held = 0.1 * rnd(n // 4, t, 4) + 0.99**0.5 * rnd(n // 4, 1, 4)
    test = unit(synth(held, truth))
    weights = probes(x, seed)
    label = {s: observe(obs, weights[s]) for s in ("one", "mean")}
    rows = {}
    tasks = [("one", k) for k in ("scan", "raw", "iter5", "iter12", "shift")]
    for group in ("one", "mean"):
        for alg in ("secant", "full"):
            tasks.append((group, alg + ("_reg" if noise else "")))
    random.Random(seed + 734).shuffle(tasks)
    store = {}
    for group, kind in tasks:
        y = label[group]
        start = sync(unit)
        if kind == "shift":
            # For this generic route the inverse price is applied before averaging.
            w, info = shift_read(unit, x, y)
        elif kind in ("raw", "scan", "iter5", "iter12"):
            w = solved(unit, y, a, b, kind)
            info = dict(reverse=0, flags=0)
        else:
            w, info = weighted_solve(unit, x, y, weights[group], kind, noise, steps)
        seconds = sync(unit) - start
        pred = unit(synth(held, w))

        def rel(v, z):
            return float((v - z).double().norm() / z.double().norm())

        key = group + "." + kind
        store[key] = w
        rows[key] = dict(
            seconds=seconds,
            wt=rel(w, truth),
            ratio=float((w - truth).double().square().mean() / 0.25),
            full=rel(pred, test),
            mean=rel(pred.mean(1), test.mean(1)),
            **info
        )
    diff = {q: rel(store["one." + q], store["one.scan"]) for q in ("iter5", "iter12", "shift")}
    print(seed, noise, [(k, round(v["wt"], 6)) for k, v in rows.items()], flush=True)
    return dict(
        device=x.device.type,
        seed=seed,
        n=n,
        t=t,
        k=k,
        noise=noise,
        steps=steps,
        rows=rows,
        diff=diff,
        scale=float(truth.double().square().mean() / 0.25),
    )


def population(unit, seed, k=4096, t=128):
    # One calibrated measurement, four replicates. Averaging the Gaussian errors is exact in law.
    a, b = fixed(unit)
    rng = torch.Generator(device=unit.device).manual_seed(seed)
    w = 0.5 * torch.randn((t, 4, k), device=unit.device, generator=rng)
    u = (a @ w).transpose(0, 1).contiguous()
    m = unit.run(u, 5)
    eta = 0.175 * torch.randn(m.shape, device=unit.device, generator=rng)
    obs = m + eta
    start = sync(unit)
    v = unit.run(obs, 4)
    elapsed = sync(unit) - start
    w2 = (a.T @ v.transpose(0, 1)) * 0.25
    err = 4 * (w - w2).double().square().mean((0, 1))
    gain = (v - u).double().norm(dim=(0, 1)) / eta.double().norm(dim=(0, 1))
    replay = unit.run(v, 5)
    return dict(
        seed=seed,
        t=t,
        k=k,
        first=float(err.sum()),
        second=float(err.square().sum()),
        gain=float(gain.max()),
        fit=float((replay - obs).abs().max()),
        seconds=elapsed,
    )


def suite_rotation():
    start = clock()
    unit = create()
    duration = sync(unit) - start
    initial = check(unit)
    extra = sensitivity(unit)
    compare_rotation(unit, 87, True, 8, 4, 3)
    population(unit, 91, 32)
    warmup = sync(unit) - start - duration
    tasks = [(s, b) for s in (1117, 1259, 1361, 1451, 1511, 1619) for b in (False, True)]
    random.Random(18816).shuffle(tasks)
    tests = [compare_rotation(unit, *q) for q in tasks]
    dense = [population(unit, 54461 + i) for i in range(16)]
    return dict(
        device=torch.cuda.get_device_name(),
        torch=str(torch.__version__),
        cuda=torch.version.cuda,
        start=duration,
        warmup=warmup,
        check=initial,
        tests=extra,
        population=dense,
        results=tests,
    )


if __name__ == "__main__":
    out = suite_rotation()
    with open("rotation_device.json", "w") as f:
        json.dump(out, f, allow_nan=False, separators=(",", ":"))
