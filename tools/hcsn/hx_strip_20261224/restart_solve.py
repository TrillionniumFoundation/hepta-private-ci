# Reconstruction from a single observed average, without replacing the decoder.
def schur(mat, b, lam):
    gram = mat.transpose(1, 2) @ mat
    gram.diagonal(dim1=1, dim2=2).add_(lam[:, None])
    rhs = mat.transpose(1, 2) @ b.T.contiguous().unsqueeze(-1)
    l, flag = torch.linalg.cholesky_ex(gram)
    return torch.cholesky_solve(rhs, l).squeeze(-1).T, flag


def mixed(hist, v, step):
    hist.append((v, step))
    if len(hist) > 7:
        hist.pop(0)
    if len(hist) == 1:
        return step
    # Each column of the unknown matrix is a separate nonlinear inverse problem.
    a = torch.stack([u for u, d in hist], -1).diff(dim=2).transpose(0, 1)
    z = torch.stack([d for u, d in hist], -1).diff(dim=2).transpose(0, 1)
    lam = z.square().sum((1, 2)) * 1e-5 + 1e-20
    c, f = schur(z, step, lam)
    candidate = step - ((a + z) @ c.T.unsqueeze(-1)).squeeze(-1).T
    return torch.where((f == 0)[None], candidate, step)


def run_solver(unit, x, target, kind, steps, init):
    n, t, d = x.shape
    k = target.size(1)
    z = x / (n * t) ** 0.5
    scale = (t / n) ** 0.5
    # Parameters are flattened as (time, feature, output).
    linear = z.flatten(1)
    history = []
    v = x.new_zeros((t * d, k))
    tau = x.new_full((k,), 0.03 / t)
    size = x.new_full((k,), 0.23 if kind == "bp" else 1.0)
    calls = reverse = scalar = 0
    rejects = x.new_zeros(k, dtype=torch.long)
    flags = x.new_zeros(k, dtype=torch.long)
    trace = []

    def predict(v, tape=False):
        nonlocal calls
        calls += 1
        u = synth(x, v.view(t, d, k))
        if tape:
            y, f = unit.run(u, 1)
        else:
            y = unit(u)
            f = None
        return (y.mean(1) - target) * scale, y, f

    for it in range(steps):
        r, y, f = predict(v, kind in ("bp", "tangent", "full"))
        loss = r.square().sum(0)
        trace.append(loss.detach())
        if kind in ("raw", "line", "mix"):
            dv = -0.573835 * (init @ (linear.T @ r))
            if kind == "mix":
                dv = mixed(history, v, dv)
        elif kind == "bp":
            reverse += 1
            g = unit.run(torch.ones_like(y), 3, f)
            grad = (
                z.transpose(0, 1).transpose(1, 2) @ (g * r[:, None, :]).transpose(0, 1)
            ).flatten(0, 1)
            dv = -(init @ grad)
        else:
            if kind == "full":
                reverse += 1
                g = unit.run(torch.ones_like(y), 3, f)
            elif kind == "tangent":
                g = f[0]
            elif kind == "secant":
                # Intervene on each total drive with the incoming state held fixed.
                # Four boundary transforms (one temporal plus three scalar), no derivative tape.
                scalar += 3
                total = unit.run(y.view(-1, 1, k), 2)
                g = ((unit(total + 0.25) - unit(total - 0.25)) * 2.0).view(n, t, k)
            else:
                raise ValueError(kind)
            j = (g.permute(2, 0, 1)[:, :, :, None] * z[None]).flatten(2)
            dv, flag = schur(j, -r, tau)
            flags += (flag != 0).long()
            dv = torch.where((flag == 0)[None], dv, torch.zeros_like(dv))
            del j
        if kind in ("raw", "mix"):
            v = v + dv
            continue
        # Independent scalar backtracking by output. The iteration cannot raise any training loss.
        active = loss > 1e-14
        nxt = v.clone()
        alpha = size
        taken = torch.zeros_like(active)
        for probe in range(22):
            alt = v + dv * alpha[None]
            score = predict(alt)[0].square().sum(0)
            good = active & (score < loss) & torch.isfinite(score)
            nxt = torch.where(good[None], alt, nxt)
            active = active & ~good
            taken |= good
            rejects += active.long()
            if not bool(active.any()):
                break
            alpha = torch.where(active, alpha * 0.5, alpha)
        if kind == "bp":
            size = torch.where(taken, (alpha * 1.5).clamp_max(0.23), size * 0.5)
        elif kind == "line":
            size = torch.where(taken, (alpha * 1.5).clamp_max(1.0), size * 0.5)
        else:
            tau = torch.where(
                taken & (alpha > 0.75), tau * 0.25, torch.where(taken, tau, 8 * tau)
            ).clamp(1e-6 / t, 1e3 / t)
        v = nxt
    last = predict(v)[0]
    trace.append(last.square().sum(0))
    return v.view(t, d, k), dict(
        trajectory=torch.stack(trace),
        calls=calls,
        reverse=reverse,
        point=scalar,
        failed=flags,
        backtracks=rejects,
    )


def value(x):
    x = float(x)
    return x if math.isfinite(x) else None


def check_result(unit, x, held, w, truth, target, test, info):
    def err(a, b):
        return value((a - b).double().norm() / b.double().norm())

    p = unit(synth(held, w))
    r = unit(synth(x, w)).mean(1)
    trace = info.pop("trajectory").double()
    trend = [value((z / trace[0].sum()).sqrt()) for z in trace.sum(1)]
    wm = err(w, truth)
    bad = wm is None or wm > 1e4
    return dict(
        train=err(r, target),
        test=err(p.mean(1), test.mean(1)),
        full=err(p, test),
        weight=wm,
        divergent=bad,
        trend=trend,
        flags=int(info.pop("failed").sum()),
        rejects=int(info.pop("backtracks").sum()),
        increases=int((trace.diff(dim=0) > 1e-10).sum()),
        **info,
    )


SOLVERS = ("raw", "line", "mix", "bp", "secant", "tangent", "full")


def data(unit, s, t, n, k):
    rng = torch.Generator(device=unit.device).manual_seed(s + t)

    def rand(*size):
        return torch.randn(*size, generator=rng, device=unit.device)

    def inputs(m):
        return 0.01**0.5 * rand(m, t, 4) + 0.99**0.5 * rand(m, 1, 4)

    x = inputs(n)
    held = inputs(n // 4)
    truth = rand(t, 4, k) / 2
    base = unit(synth(x, truth))
    test = unit(synth(held, truth))
    extra = 0.35 * rand(n, t, k)
    return x, held, truth, base, test, extra


def setup_matrix(x):
    z = x.flatten(1).double()
    return torch.linalg.inv((z.T @ z) / (x.shape[0] * x.shape[1])).float()


def case(unit, seed, t, n, k, steps=12, noise=False, methods=SOLVERS):
    x, held, truth, base, test, extra = data(unit, seed, t, n, k)
    target = (base + extra if noise else base).mean(1).contiguous()
    start = sync(unit)
    init = setup_matrix(x)
    prep = sync(unit) - start
    rows = {}
    seq = list(methods)
    random.Random(52455 + seed + t).shuffle(seq)
    for method in seq:
        start = sync(unit)
        w, info = run_solver(unit, x, target, method, steps, init)
        elapsed = sync(unit) - start
        row = check_result(unit, x, held, w, truth, target, test, info)
        rows[method] = dict(seconds=elapsed, **row)
        print(
            seed,
            t,
            noise,
            method,
            *(
                None if v is None else f"{v:.4g}"
                for v in (elapsed, row["train"], row["weight"], row["test"], row["full"])
            ),
            row["calls"],
            row["flags"],
            flush=True,
        )
    return dict(
        seed=seed,
        t=t,
        noise=noise,
        n=n,
        k=k,
        steps=steps,
        prep=prep,
        rows=rows,
        device=x.device.type,
    )


def create(smoke=False):
    if smoke:
        torch.set_num_threads(1)
    device = torch.device("cpu" if smoke else "cuda:0")
    torch.zeros(1, device=device)
    if not smoke:
        torch.cuda.synchronize(device)
    return Stream(device)


def suite_solve():
    start = clock()
    unit = create()
    duration = sync(unit) - start
    checks = check(unit)
    case(unit, 43, 8, 256, 4, 3)
    warmup = sync(unit) - start - duration
    tasks = [(s, t, False) for s in (137, 233, 331, 419, 547, 677) for t in (8, 32, 128)]
    tasks.extend((s, 128, True) for s in (419, 547, 677))
    random.Random(2114).shuffle(tasks)
    records = [case(unit, s, t, 2048, 16, noise=noise) for s, t, noise in tasks]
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
    d = suite_solve()
    with open("solve_device.json", "w") as f:
        json.dump(d, f, allow_nan=False, separators=(",", ":"))
