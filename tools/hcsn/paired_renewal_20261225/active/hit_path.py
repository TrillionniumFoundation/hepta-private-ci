"""Replicate a sender using just the two decoded hit messages and public reset law."""

from pathlib import Path
from hashlib import sha256
import torch, json, sys
from grid_trials import load_kernel, PIN, DT
from grid_feedback import simplex
from grid_obs import catalog
from hit_scale import unit, quote, read, quantize, inverse
from dual_hit import moments, rates, law, recover, midpoint, interior

BITS = (None, 16, 24)
CODES = ("linear", "log", "odds")
PROBES = ("active", "center", "mix")
N = 32


def weights(m):
    w = m[..., : N - 1]
    f = w.sum(-1, keepdim=True)
    if not (f > 0).all():
        raise ArithmeticError("no active prior")
    c = torch.zeros_like(w)
    c[..., N // 2 - 1] = 1
    return torch.stack([w / f, c, w / 2 + (1 - f / 2) * c])


def draw(seed, L):
    k = load_kernel()
    g = torch.Generator().manual_seed(seed)
    raw = 0.6 * torch.randn((16, 8), dtype=DT, generator=g)
    t = 0.05 + 1.45 * torch.rand((16, L), dtype=DT, generator=g)
    sym = torch.randint(-1, 2, (16, L), generator=g)
    rel = torch.rand((16, L), dtype=DT, generator=g)
    up, dn = k.basis(N - 1, "renewal")
    # Derive each public reset block independently using fixed dummy driving rates.
    bs = []
    reset = []
    truth = []
    checks = []
    for i, vec in enumerate(raw):
        cell = k.DifferentiableRenewalCell(vec)
        p = cell.law(sym[i], rel[i])
        b = p["boundary"]
        bs.append(b)
        truth.append(torch.stack([p["drift"], p["diffusion"].expand(L)], -1))
        fixed = {
            name: p[name]
            for name in (
                "boundary",
                "reset_plus",
                "reset_minus",
                "reset_sd",
                "recovery_rate",
            )
        }
        q = k.generator_from_physical(dict(**fixed, diffusion=0.5, drift=0.0))
        reset.append(torch.cat([torch.zeros_like(q[:-2]), q[-2:]]))
        checks.append(cell.transition(t[i], sym[i], rel[i]))
    ctl = torch.stack(truth, 1)
    public = (torch.stack(bs), up, dn, torch.stack(reset))
    return t.T, ctl, public, torch.stack(checks, 1)


def transition(control, dt, public):
    b, up, dn, reset = public
    mu, s = control.unbind(-1)
    dx = (2 / N) * b
    k = (s / dx).square() / 2
    l = mu / (2 * dx)
    Q = (k + l)[..., None, None] * up + (k - l)[..., None, None] * dn + reset
    P = torch.matrix_exp(dt[..., None, None] * Q)
    assert (P.sum(-1) - 1).abs().max() < 1e-10 and P.min() > -1e-13
    return P


def advance(m, P):
    n = (m.unsqueeze(-2) @ P).squeeze(-2)
    return n / n.sum(-1, keepdim=True)


def keyframes(states):
    order = [31, *range(31), 32]
    M = catalog(33)["blend"][:, 1:]
    a = (M.amax(1) + M.amin(1)) / 2
    s = (M.amax(1) - M.amin(1)) / 1.9
    signal = (states[..., order] @ M.T - a) / s
    msg = quote((1 + signal) / 2)
    codes = torch.stack([quantize(msg, b) for b in BITS])
    y = (2 * read(codes) - 1) * s + a
    recovered = simplex(y @ torch.linalg.inv(M).T)
    return recovered[..., [*range(1, 32), 0, 32]]


def packets(truth, params, b):
    prior = weights(truth[:-1])
    z = rates(*params.unbind(-1), b)
    h = moments(z, prior)[0]
    v = quote(torch.stack([unit(h, scheme) for scheme in CODES]))
    recv = read(torch.stack([quantize(v, bits) for bits in BITS]))
    received = torch.stack(
        [inverse(recv[:, j], name) for j, name in enumerate(CODES)], 1
    )
    # A separate two-number control directly transmits bounded physical parameters.
    start = params.new_tensor([-1.1, 0.35])
    diff = params.new_tensor([2.2, 0.45])

    def direct(bits):
        l = 2**bits - 1
        return start + diff * (((params - start) / diff * l).round() / l)

    base = torch.stack([params, direct(16), direct(24)])
    return received, base


def decode_step(old, obs, b):
    # Axes: periodic correction, bits, code, probe, chain, coordinates.
    actual = weights(old).movedim(0, 3)
    w = torch.stack([actual[:, :, :, i, i] for i in range(3)], 3)
    z, ok, _ = recover(obs, w)
    mid = midpoint(obs[:, :, 1])
    z[:, :, :, 1] = mid
    ok[:, :, :, 1] = (
        interior(obs[:, :, 1])
        & torch.isfinite(mid).all(-1)
        & (mid[..., 1] > mid[..., 0].abs())
    )
    raw = law(z, b)
    ok &= torch.isfinite(raw).all(-1)
    lower = raw.new_tensor([-1.1, 0.35])
    upper = raw.new_tensor([1.1, 0.8])
    clamped = raw.clamp(lower, upper)
    gap = (clamped - raw).abs().amax(-1)
    # Shape-preserving dummy only after a hard failure. Excluded from metrics.
    return torch.where(ok[..., None], clamped, raw.new_tensor([0.0, 0.5])), ok, gap


def worst(v, mask):
    return float(v[mask].max()) if mask.any() else None


def simulate(seed, L):
    t, p, public, ref = draw(seed, L)
    start = p.new_zeros(16, N + 1)
    start[:, N // 2 - 1] = 1
    path = [start]
    for P in ref:
        path.append(advance(path[-1], P))
    truth = torch.stack(path)
    obs, base = packets(truth, p, public[0])
    anchors = keyframes(truth[8:L:8])
    dims = (2, 3, 3, 3, 16)
    state = start.expand(*dims, -1).clone()
    current = start.expand(3, -1, -1)
    log = []
    direct = []
    live = torch.ones(dims, dtype=torch.bool)
    for j in range(L):
        if j and j % 8 == 0:
            state[1] = anchors[:, j // 8 - 1, None, None]
        est, ok, gap = decode_step(state, obs[:, :, :, j], public[0])
        live = live & ok
        M = transition(est.reshape(-1, 16, 2), t[j], public)
        state = advance(state, M.reshape(*dims, N + 1, N + 1))
        ctrl = (est - p[j]).abs()
        offset = (state - truth[j + 1]).abs()
        log.append(
            torch.stack(
                [
                    live.double(),
                    gap,
                    ctrl[..., 0],
                    ctrl[..., 1],
                    offset.sum(-1),
                    offset[..., -2:].sum(-1),
                ]
            )
        )
        P = transition(base[:, j], t[j], public)
        current = advance(current, P)
        direct.append((current - truth[j + 1]).abs().sum(-1))
    log = torch.stack(log, -1)
    direct = torch.stack(direct, -1)
    records = {}
    for a in range(2):
        for i, bits in enumerate(BITS):
            for f, code in enumerate(CODES):
                for g, probe in enumerate(PROBES):
                    key = f"{bits}_{code}_{probe}_{a * 8}"
                    v = log[:, a, i, f, g]
                    mask = v[0].bool()
                    records[key] = dict(
                        completed=int(mask[:, -1].sum()),
                        observed=int(mask.sum()),
                        min_length=int(mask.sum(-1).min()),
                        outside=int(((v[1] > 1e-9) & mask).sum()),
                        peak=[worst(x, mask) for x in v[1:]],
                        last=worst(v[4, :, -1], mask[:, -1]),
                        scalar_count=2 * L + a * ((L - 1) // 8) * 33,
                    )
    return dict(
        seed=seed,
        steps=L,
        chains=16,
        active_min=float(truth[..., : N - 1].sum(-1).min()),
        direct=[dict(peak=float(u.max()), last=float(u[:, -1].max())) for u in direct],
        rows=records,
    )


def run(seed, L):
    torch.set_num_threads(1)
    deps = [
        "hit_path.py",
        "grid_obs.py",
        "grid_feedback.py",
        "grid_trials.py",
        "dual_hit.py",
        "hit_scale.py",
        "abandonment.py",
        "../quotes.py",
    ]
    with torch.no_grad():
        d = simulate(seed, L)
    return dict(
        kernel=PIN,
        source={f: sha256(Path(f).read_bytes()).hexdigest() for f in deps},
        torch=str(torch.__version__),
        result=d,
    )


if __name__ == "__main__":
    print(
        json.dumps(run(*map(int, sys.argv[1:])), allow_nan=False, separators=(",", ":"))
    )
