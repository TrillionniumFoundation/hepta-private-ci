"""Simultaneous renewal-law, event and repeated-boundary feedback checks."""

from pathlib import Path
from hashlib import sha256
import torch, json, sys
from hit_path import draw, BITS
from grid_trials import PIN, DT
from renewal_hit import forward, decode
from hit_scale import quote, read, quantize


def reference(controls, public, lam, start):
    """The old full basis keeps LOWER first. Permute only for comparison and first input."""
    b, up, dn, reset = public
    mu, s = controls.unbind(-1)
    dx = (2 / 32) * b
    r = 0.5 * ((s / dx).square() + mu / dx)
    l = 0.5 * ((s / dx).square() - mu / dx)
    Q = r[..., None, None] * up + l[..., None, None] * dn + reset
    I = torch.eye(33, dtype=DT)
    allP = torch.linalg.solve(lam * I - Q, I.expand_as(Q))
    assert Q.sum(-1).abs().max() < 1e-11
    reorder = [*range(31), 32, 31]
    prev = start[:, reorder]
    seq = []
    counts = []
    for j, P in enumerate(allP):
        row = (prev[:, None, :] @ P).squeeze(1)
        counts.append(torch.stack([r[j] * row[:, 30], l[j] * row[:, 0]], -1))
        prev = lam * row
        seq.append(prev[:, reorder])
    return torch.stack(seq), torch.stack(counts)


def send(controls, b, gamma, R, lam, start):
    m = start
    states = []
    event = []
    stats = []
    for p in controls:
        m, q, h = forward(m, p, b, gamma, R, lam)
        states.append(m)
        event.append(q)
        stats.append(h)
    prob = torch.stack(stats)
    odds = prob.log() - torch.log1p(-prob.sum(-1, keepdim=True))
    level = (odds + 64) / 76
    msg = quote(level)
    return (
        torch.stack(states),
        torch.stack(event),
        msg,
        [float(odds.min()), float(odds.max())],
    )


def inverse(p):
    z = 76 * read(p) - 64
    return torch.cat([z, torch.zeros_like(z[..., :1])], -1).softmax(-1)[..., :2]


def maximum(x, valid):
    return float(x[valid].max()) if valid.any() else None


def receive(price, b, gamma, R, lam, start):
    """No true states or driving parameters enter this procedure."""
    state = start[None].expand(3, -1, -1)
    observed = inverse(torch.stack([quantize(price, bits) for bits in BITS]))
    low = price.new_tensor([-1.1, 0.35])
    hi = price.new_tensor([1.1, 0.8])
    valid = torch.ones_like(state[..., 0], dtype=torch.bool)
    rows = []
    for obs in observed.unbind(1):
        theta, q, ok, err = decode(state, obs, b, gamma, R, lam)
        valid = valid & ok
        # Box projection changes only this step's movement law, never observed prices.
        ctl = torch.where(
            valid[..., None], theta.clamp(low, hi), theta.new_tensor([0.0, 0.5])
        )
        candidate, events, _ = forward(state, ctl, b, gamma, R, lam)
        state = candidate / candidate.sum(-1, keepdim=True)
        rows.append((valid, theta, ctl, q, state, events, err))
    return [torch.stack(a, 1) for a in zip(*rows, strict=True)]


def stats(received, states, counts, controls):
    alive, theta, ctl, q, path, event, err = received
    records = {}
    for i, bits in enumerate(BITS):
        mask = alive[i]

        def peak(t):
            return maximum(t, mask)

        def abs2(t):
            return peak(t.abs().amax(-1))

        delta = (path[i] - states).abs().sum(-1)
        records[str(bits)] = dict(
            done=int(mask[-1].sum()),
            total=int(mask.sum()),
            shortest=int(mask.sum(0).min()),
            outside=int((((theta[i] - ctl[i]).abs().amax(-1) > 1e-9) & mask).sum()),
            raw=abs2(theta[i] - controls),
            after=abs2(ctl[i] - controls),
            decoded_count=abs2(q[i] - counts),
            new_count=abs2(event[i] - counts),
            residual=peak(err[i]),
            accumulated=abs2((event[i] - counts).cumsum(0)),
            L1=peak(delta),
            last=maximum(delta[-1], mask[-1]),
        )
    return records


@torch.no_grad()
def run(seed, L):
    torch.set_num_threads(1)
    t, p, public, _ = draw(seed, L)
    b = public[0]
    fixed = public[3][:, -2:, :31].flip(-2)
    gamma = fixed.sum(-1)
    R = fixed / gamma[..., None]
    tests = []
    for lam in (0.2, 0.8, 4.0):
        for mode in ["center", "refractory"]:
            x = torch.zeros(16, 33, dtype=DT)
            if mode == "center":
                x[:, 15] = 1
            else:
                x[:8, 31] = 1
                x[8:, 32] = 1
            states, counts = reference(p, public, lam, x)
            path, q, prices, span = send(p, b, gamma, R, lam, x)
            delta = [
                float(a.abs().max())
                for a in (states - path, counts - q, 1 - path.sum(-1))
            ]
            assert max(delta) < 1e-9 and path.min() >= 0
            decoded = receive(prices, b, gamma, R, lam, x)
            r = stats(decoded, states, counts, p)
            tests.append(
                dict(
                    lam=lam,
                    mode=mode,
                    range=span,
                    gap=delta,
                    peak_count=float(q.sum(-1).max()),
                    records=r,
                )
            )
    files = [
        "renewal_path.py",
        "renewal_hit.py",
        "dual_hit.py",
        "grid_trials.py",
        "hit_path.py",
        "hit_scale.py",
        "abandonment.py",
        "../quotes.py",
    ]
    return dict(
        source={s: sha256(Path(s).read_bytes()).hexdigest() for s in files},
        kernel=PIN,
        seed=seed,
        steps=L,
        chains=16,
        tests=tests,
    )


if __name__ == "__main__":
    print(
        json.dumps(run(*map(int, sys.argv[1:])), separators=(",", ":"), allow_nan=False)
    )
