"""Finite renewal benchmark. Dense reference uses CPU, both timed paths use the requested device."""

import torch, math, time, hashlib, statistics
from renewal_hit import (
    forward,
    dense,
    green_factors,
    solve2,
    restart,
    effective,
    decode,
)
from dual_hit import rates


def explicit(state, theta, b, gamma, R, lam=0.8):
    """Quadratic Green representation, charged to the same hardware as the scan."""
    n = state.size(-1) - 1
    H, c = green_factors(theta, b, n, lam)
    rho = gamma / (gamma + lam)
    f = effective(state, R, rho, 0.0)
    rhs = (f[..., None] * H).sum(-2)
    K = rho[..., None] * (R @ H)
    q = solve2(torch.eye(2, device=b.device, dtype=b.dtype) - K.mT, rhs)
    p = f + restart(q * rho, R)
    v, u = H[..., 0], H[..., 1]
    j = torch.arange(n - 1, device=b.device)
    M = torch.where(
        j[:, None] <= j[None],
        v[..., None] * u[..., None, :],
        u[..., None] * v[..., None, :],
    )
    a = lam * (p.unsqueeze(-2) @ M).squeeze(-2) * c
    return (
        torch.cat([a, (state[..., -2:] + q) * (1 - rho)], -1),
        q,
        q / p.sum(-1, keepdim=True),
    )


def sample(n, k):
    g = torch.Generator().manual_seed(82814 + n)

    def u(*dims):
        return torch.rand(*dims, generator=g, dtype=torch.float64)

    x = u(k, n + 1)
    x /= x.sum(1, keepdim=True)
    p = u(k, 2) * u(k, 2)
    p[:, 0] = u(k) * 2.2 - 1.1
    p[:, 1] = u(k) * 0.45 + 0.35
    b = u(k) * 0.4 + 0.8
    y = u(k, 2) * 1.75 + 0.25
    R = u(k, 2, n - 1)
    R /= R.sum(2, keepdim=True)
    for j in range(16):
        x[j].zero_()
        x[j, [0, n - 2, n - 1, n][j % 4]] = 1
        p[j, 0] = 1.1 if j & 4 else -1.1
        p[j, 1] = 0.35 if j & 8 else 0.8
        b[j] = 1.2 if j & 8 else 0.8
        y[j] = y.new_tensor([2.0, 0.25]) if j & 1 else y.new_tensor([0.25, 2.0])
    return (x, p, b, y, R)


def target(args, impl, lam):
    x = [v.detach().requires_grad_(True) for v in args]
    state, q = impl(*x, lam)[:2]
    loss = (
        state
        * torch.arange(1, state.size(1) + 1, device=state.device, dtype=state.dtype)
        / state.size(1)
    ).sum() + (0.17 * q[:, 0] - 0.29 * q[:, 1]).sum()
    grads = torch.autograd.grad(loss, x)
    return (state.detach(), q.detach(), *grads)


def sync(device):
    if device == "cuda":
        torch.cuda.synchronize()
    return time.perf_counter()


def errors(a, b):
    return [
        float((v.detach().cpu() - w.detach().cpu()).abs().max())
        for v, w in zip(a, b, strict=True)
    ]


def check(args, device, lam):
    full = target(args, dense, lam)
    data = [v.to(device) for v in args]
    scan = target(data, forward, lam)
    other = target(data, explicit, lam)
    e = errors(scan, full)
    q = errors(scan, other)
    u, c, h = forward(*data, lam)
    mass = float((u.sum(-1) - 1).abs().max())
    theta, count, ok, _ = decode(data[0], h, data[2], data[3], data[4], lam)
    # Counterfactual with the destination-dependent drift factor omitted.
    n = u.size(1) - 1
    k = rates(*data[1].unbind(1), data[2], n, lam)[:, 0:1]
    j = torch.arange(1, n, dtype=k.dtype, device=device)
    broken = (u[:, :-2] * ((n - 2 * j) * k).exp()).sum(-1) + u[:, -2:].sum(-1)
    bad = float((broken - 1).abs().max())
    assert bad > 0.1 and mass < 1e-9 and u.min() >= 0 and c.min() > 0
    assert max(e[:2]) < 1e-8 and max(e[2:]) < 1e-6 and max(q) < 1e-7
    return dict(
        lam=lam,
        vs_solve=e,
        vs_explicit=q,
        mass=mass,
        broken=bad,
        min=float(u.min()),
        max_count=float(c.sum(-1).max()),
        decoded=int(ok.sum()),
        parameter_error=errors([theta, count], [data[1], c]),
    )


def timing(device, args, back, rounds):
    rows = []

    def apply(op):
        if back:
            target(args, op, 0.8)
        else:
            op(*args, 0.8)

    for fn in [forward, explicit]:
        apply(fn)
    # Alternate order, synchronize at both edges of every group.
    for j in range(rounds):
        ts = {}
        for name, fn in [("scan", forward), ("quadratic", explicit)][
            :: 1 if j % 2 == 0 else -1
        ]:
            start = sync(device)
            for _ in range(3):
                apply(fn)
            ts[name] = (sync(device) - start) / 3
        rows.append(ts)
    return dict(
        median={
            x: statistics.median(t[x] for t in rows) for x in ("scan", "quadratic")
        },
        raw=rows,
    )


def run(device="cpu", small=False):
    torch.set_num_threads(1)
    k = 64 if small else 512
    tests = 32 if small else 128
    count = 2 if small else 8
    records = []
    for n in (32, 64, 128):
        pack = sample(n, k)
        key = hashlib.sha256(b"".join(x.numpy().tobytes() for x in pack)).hexdigest()
        cases = [
            check(tuple(x[:tests] for x in pack), device, L) for L in (0.2, 0.8, 4.0)
        ]
        args = tuple(x.to(device) for x in pack)
        times = [timing(device, args, back, count) for back in (False, True)]
        records.append(dict(n=n, digest=key, cases=cases, times=times))
        print(n, [r["decoded"] for r in cases], flush=True)
    return dict(
        torch=str(torch.__version__),
        device=device,
        size=k,
        reference="cpu",
        tested=tests,
        rounds=count,
        records=records,
        valid=all(math.isfinite(q["mass"]) for r in records for q in r["cases"]),
    )
