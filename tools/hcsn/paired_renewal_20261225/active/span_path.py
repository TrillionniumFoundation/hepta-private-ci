"""Fixed t on both sides. Exponential observation is a separate, two-number message."""

from pathlib import Path
from hashlib import sha256
import torch, json, sys
from grid_trials import PIN
from hit_path import draw, BITS
from hit_scale import quote, read, quantize, unit, inverse
from span_fixed import augmented, uniform
from renewal_hit import forward, decode


@torch.no_grad()
def run(seed, L):
    torch.set_num_threads(1)
    t, p, public, old = draw(seed, L)
    b = public[0]
    reset = public[3][:, -2:, :31].flip(-2)
    gamma = reset.sum(-1)
    R = reset / gamma[..., None]
    m = p.new_zeros(16, 33)
    m[:, 15] = 1
    paths = [m]
    seq = []
    obs = []
    order = [*range(31), 32, 31]
    checks = []
    for j in range(L):
        n, c = augmented(m, p[j], b, gamma, R, t[j])
        actual = (m[:, None, order] @ old[j]).squeeze(1)[:, order]
        checks.append((n - actual).abs().max())
        _, counter, h = forward(m, p[j], b, gamma, R, 0.8)
        paths.append(n)
        seq.append(c)
        obs.append((counter, h))
        m = n
    pref = torch.stack(paths)
    ref = torch.stack(seq)
    clock, measure = (torch.stack(a) for a in zip(*obs, strict=True))
    assert float((pref.sum(-1) - 1).abs().max()) < 1e-10
    # Send no reference states. All decoder calls below use only their current mass.
    prices = quote(unit(measure.log(), "odds"))
    packet = torch.stack([quantize(prices, bits) for bits in BITS])
    dec = inverse(read(packet), "odds")
    x = pref[0][None].expand(len(BITS), -1, -1)
    valid = torch.ones(*x.shape[:-1], dtype=torch.bool)
    records = []
    low = x.new_tensor([-1.1, 0.35])
    high = x.new_tensor([1.1, 0.8])
    for j in range(L):
        z, _, ok, res = decode(x, dec[:, j], b, gamma, R, 0.8)
        valid = valid & ok
        safe = torch.where(
            valid[..., None], z.clamp(low, high), z.new_tensor([0.0, 0.5])
        )
        # One additional time-update with the exact parameters isolates approximation error.
        inp = torch.cat([x, pref[j : j + 1]])
        ctl = torch.cat([safe, p[j : j + 1]])
        v, f = uniform(inp, ctl, b, gamma, R, t[j])
        x = v[:-1] / v[:-1].sum(-1, keepdim=True)
        records.append((valid, z, safe, x, f[:-1], v[-1], f[-1], res))
    alive, z, safe, est, count, step, instant, res = (
        torch.stack(a) for a in zip(*records, strict=True)
    )
    result = {}
    for j, bits in enumerate(BITS):
        mask = alive[:, j]

        def peak(x):
            return float(x[mask].abs().max()) if mask.any() else None

        e = count[:, j] - ref
        last = (est[:, j] - pref[1:]).abs().sum(-1)
        result[str(bits)] = dict(
            done=int(mask[-1].sum()),
            steps=int(mask.sum()),
            shortest=int(mask.sum(0).min()),
            outside=int((((safe[:, j] - z[:, j]).abs().amax(-1) > 1e-9) & mask).sum()),
            raw=peak(z[:, j] - p),
            after=peak(safe[:, j] - p),
            L1=peak(last),
            res=peak(res[:, j]),
            one=peak(e),
            accumulated=peak(e.cumsum(0)),
        )
    paths = [
        "span_path.py",
        "span_fixed.py",
        "hit_path.py",
        "dual_hit.py",
        "hit_scale.py",
        "renewal_hit.py",
        "../quotes.py",
        "abandonment.py",
        "grid_trials.py",
    ]
    return dict(
        source={k: sha256(Path(k).read_bytes()).hexdigest() for k in paths},
        kernel=PIN,
        seed=seed,
        L=L,
        chains=16,
        records=result,
        t=[float(t.min()), float(t.max())],
        old=float(torch.stack(checks).max()),
        step=[float((step - pref[1:]).abs().max()), float((instant - ref).abs().max())],
        wrong_clock=float((ref - clock).abs().max()),
        data=sha256(p.numpy().tobytes() + t.numpy().tobytes()).hexdigest(),
    )


if __name__ == "__main__":
    print(
        json.dumps(run(*map(int, sys.argv[1:])), separators=(",", ":"), allow_nan=False)
    )
