"""One specified unit-norm observation per trajectory. An explicit full-data reference is separate."""


def probes(x, seed):
    n, t, _ = x.shape
    assert not (t & (t - 1)) and n % t == 0
    draws = torch.Generator(device=x.device).manual_seed(seed + 63001)
    sign = torch.randint(2, (n, t), generator=draws, device=x.device).float() * 2 - 1
    h = x.new_ones(1, 1)
    while len(h) < t:
        left = torch.cat([h, h], 1)
        right = torch.cat([h, -h], 1)
        h = torch.cat([left, right], 0)
    single = torch.eye(t, device=x.device).repeat_interleave(n // t, 0)
    return {
        "mean": torch.ones_like(sign) / t**0.5,
        "random": sign / t**0.5,
        "walsh": h.repeat_interleave(n // t, 0) / t**0.5,
        "one": single,
    }


def observe(u, weights):
    return (weights[:, :, None] * u).sum(1)


def shift_read(unit, x, label):
    n, t, d = x.shape
    k = label.size(1)
    m = n // t
    # The one-time assignment is fixed by contiguous bundles of m examples.
    rows = x.view(t, m, t, d)
    idx = torch.arange(t, device=x.device)
    a = rows[idx, :, idx, :].double()
    proj = torch.linalg.solve(a.transpose(1, 2) @ a, a.transpose(1, 2)).float()
    drive = unit.run(label.reshape(n, 1, k), 2).reshape(t, m, k)
    w = x.new_zeros((t, d, k))
    w[0] = proj[0] @ drive[0]
    for i in range(1, t):
        # Evaluate the previous inferred path and use the last scalar price to expose feedback.
        # The last drive is exactly zero because the row has not been written.
        u = synth(rows[i, :, : i + 1].contiguous(), w[: i + 1])
        z = unit(u)[:, -1:, :].contiguous()
        h = unit.run(z, 2).squeeze(1)
        w[i] = proj[i] @ (drive[i] - h)
    return w, {"reverse": 0, "calls": t - 1, "point": t, "flags": 0}


def direct_read(unit, x, label):
    u = unit.run(label, 2)
    a = x.transpose(0, 1).double()
    p = torch.linalg.solve(a.transpose(1, 2) @ a, a.transpose(1, 2)).float()
    return p @ u.transpose(0, 1), {"reverse": 0, "calls": 1, "point": 0, "flags": 0}


def weighted_solve(unit, x, label, weights, kind, noise, steps=12):
    n, t, d = x.shape
    k = label.size(1)
    scale = n**-0.5
    z = x * scale
    reg = (0.35**2 / (n * 0.25)) if noise and kind.endswith("_reg") else 0.0
    mode = kind.removesuffix("_reg")
    v = x.new_zeros((t * d, k))
    tau = x.new_full((k,), 0.03 / t)
    flags = x.new_zeros(k, dtype=torch.long)
    wt = weights[:, :, None].expand(-1, -1, k).contiguous()
    calls = reverse = point = 0
    trends = []

    def measure(w, tape=False):
        nonlocal calls
        calls += 1
        u = synth(x, w.view(t, d, k))
        if tape:
            y, f = unit.run(u, 1)
        else:
            y, f = unit(u), None
        r = (observe(y, weights) - label) * scale
        obj = r.square().sum(0) + reg * w.square().sum(0)
        return obj, r, y, f

    for i in range(steps):
        loss, r, y, f = measure(v, mode != "secant")
        trends.append(loss.sum())
        if mode == "full":
            response = unit.run(wt, 3, f)
            reverse += 1
        elif mode == "tangent":
            response = wt * f[0]
        else:
            assert mode == "secant"
            total = unit.run(y.reshape(-1, 1, k), 2)
            response = wt * ((unit(total + 0.25) - unit(total - 0.25)) * 2.0).view(n, t, k)
            point += 3
        a = (response.permute(2, 0, 1)[:, :, :, None] * z[None]).flatten(2)
        gram = a.transpose(1, 2) @ a
        gram.diagonal(dim1=1, dim2=2).add_(tau[:, None] + reg)
        rhs = -(a.transpose(1, 2) @ r.T.contiguous().unsqueeze(-1)).squeeze(-1).T - reg * v
        lower, flag = torch.linalg.cholesky_ex(gram)
        dv = torch.cholesky_solve(rhs.T.contiguous().unsqueeze(-1), lower).squeeze(-1).T
        flags += (flag != 0).long()
        dv = torch.where((flag == 0)[None], dv, torch.zeros_like(dv))
        del a, gram
        active = loss > 1.0e-14
        updated = torch.zeros_like(active)
        size = torch.ones_like(loss)
        next_v = v.clone()
        for _ in range(22):
            test = v + dv * size[None]
            candidate = measure(test)[0]
            ok = active & (candidate < loss) & torch.isfinite(candidate)
            next_v = torch.where(ok[None], test, next_v)
            updated |= ok
            active &= ~ok
            if not bool(active.any()):
                break
            size = torch.where(active, size * 0.5, size)
        tau = torch.where(
            updated & (size > 0.75), tau * 0.25, torch.where(updated, tau, tau * 8)
        ).clamp(1.0e-6 / t, 1.0e3 / t)
        v = next_v
    trends.append(measure(v)[0].sum())
    trace = torch.stack(trends)
    return v.view(t, d, k), dict(
        reverse=reverse,
        calls=calls,
        point=point,
        flags=int(flags.sum()),
        first=float(trace[0]),
        last=float(trace[-1]),
        increase=int((trace.diff() > 1.0e-5).sum()),
        penalty=reg,
    )


def linear_solve(x, label, weights, noise):
    n, t, d = x.shape
    z = (x * weights[:, :, None]).flatten(1).double()
    gram = z.T @ z
    reg = 0.35**2 / 0.25 if noise else 0.0
    gram.diagonal().add_(reg)
    ans = torch.linalg.solve(gram, z.T @ label.double())
    return ans.view(t, d, -1).float(), dict(reverse=0, calls=0, point=0, flags=0)


def compare(unit, seed, noise, t=128, n=2048, k=16, steps=12):
    x, held, truth, base, test, extra = data(unit, seed, t, n, k)
    tables = probes(x, seed)
    linear = synth(x, truth)
    val = synth(held, truth)
    rhs = base + extra if noise else base
    lin_obs = linear + extra if noise else linear
    solvers = ["linear", "secant", "tangent", "full"]
    if noise:
        solvers += ["secant_reg", "full_reg"]
    tasks = [(name, mode) for name in tables for mode in solvers] + [
        ("one", "shift"),
        ("all", "direct"),
    ]
    random.Random(7675 + seed).shuffle(tasks)
    rows = {}

    def rel(a, b):
        return float((a - b).double().norm() / b.double().norm())

    for name, kind in tasks:
        # Labels are constructed by the scorer. Solvers have no teacher access.
        use_lin = kind == "linear"
        v = lin_obs if use_lin else rhs
        h = val if use_lin else test
        weights = tables.get(name)
        label = v if name == "all" else observe(v, weights)
        start = sync(unit)
        if kind == "linear":
            w, info = linear_solve(x, label, weights, noise)
        elif kind == "shift":
            w, info = shift_read(unit, x, label)
        elif kind == "direct":
            w, info = direct_read(unit, x, label)
        else:
            w, info = weighted_solve(unit, x, label, weights, kind, noise, steps)
        sec = sync(unit) - start
        y = synth(x, w)
        z = synth(held, w)
        if not use_lin:
            y = unit(y)
            z = unit(z)
        if name != "all":
            y = observe(y, weights)
        fit = rel(y, label)
        wt = rel(w, truth)
        mean = rel(z.mean(1), h.mean(1))
        whole = rel(z, h)
        ratio = float((w - truth).double().square().mean() / 0.25)
        ident = name + "." + kind
        rows[ident] = dict(
            seconds=sec, obs=fit, weight=wt, test=mean, full=whole, ratio=ratio, **info
        )
    print(
        seed,
        noise,
        [
            (key, round(r["weight"], 5))
            for key, r in rows.items()
            if "secant" in key or "shift" in key
        ],
        flush=True,
    )
    diag = {}
    for name, w in tables.items():
        gram = w.T @ w
        identity = torch.eye(t, device=x.device) * n / t
        z = (x * w[:, :, None]).flatten(1).double()
        spec = torch.linalg.eigvalsh(z.T @ z)
        cov = torch.linalg.eigvalsh(
            z.T @ z + 0.35**2 / 0.25 * torch.eye(t * 4, device=x.device, dtype=torch.double)
        )
        diag[name] = dict(
            maxnorm=float((w.square().sum(1) - 1.0).abs().max()),
            isotropic=float((gram - identity).norm() / identity.norm()),
            smallest=float(spec[0]),
            largest=float(spec[-1]),
            linear_bayes=float((0.35**2 / 0.25 / cov).mean()),
        )
    return dict(
        seed=seed,
        n=n,
        k=k,
        t=t,
        noise=noise,
        steps=steps,
        diagnostics=diag,
        rows=rows,
        device=x.device.type,
        truth_scale=float(truth.double().square().mean() / 0.25),
    )


def suite_probes():
    start = clock()
    unit = create()
    duration = sync(unit) - start
    checks = check(unit)
    compare(unit, 123, True, 8, 128, 4, 3)
    warmup = sync(unit) - start - duration
    tasks = [(s, n) for s in (419, 547, 677, 757, 859, 971) for n in (False, True)]
    random.Random(41744).shuffle(tasks)
    records = [compare(unit, *args) for args in tasks]
    return dict(
        start=duration,
        warmup=warmup,
        check=checks,
        device=torch.cuda.get_device_name(),
        torch=str(torch.__version__),
        cuda=torch.version.cuda,
        results=records,
    )


if __name__ == "__main__":
    with open("probe_device.json", "w") as f:
        json.dump(suite_probes(), f, allow_nan=False, separators=(",", ":"))
