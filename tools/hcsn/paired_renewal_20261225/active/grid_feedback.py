"""Closed-loop state transfer with finite-resolution prices and simple baselines."""

from hashlib import sha256
from pathlib import Path
import math, json
import torch
from grid_trials import DT, load_kernel, PIN
from grid_obs import catalog, Q0, DQ, boundary, invert_quotes

NAMES = ("blend32", "blend33", "aligned32", "mass32", "mass33")
SCHEMES = ("Q16", "Q24", "range16", "range24", "continuous")


def simplex(x):
    """Euclidean projection, using the sorted active set."""
    z = x.sort(-1, descending=True).values
    k = torch.arange(1, 1 + x.size(-1), dtype=x.dtype)
    a = ((z.cumsum(-1) - 1) / k).amax(-1, keepdim=True)
    out = (x - a).relu()
    assert (out.sum(-1) - 1).abs().max() < 1e-12
    return out


def operators():
    c = catalog(32)
    eye = torch.eye(33, dtype=DT)
    pack = [c["blend"], catalog(33)["blend"][:, 1:], c["aligned"], eye[1:], eye]
    bank = []
    for i, M in enumerate(pack):
        high, low = M.amax(1), M.amin(1)
        s = (high - low) / 1.9
        center = (high + low) / 2
        A = (M - center[:, None]) / s[:, None]
        # z = A*p. Choose a linear map plus bias for full and reduced mass.
        if len(M) == 32:
            B = torch.linalg.inv((M[:, 1:] - M[:, :1]) / s[:, None])
            B = torch.cat([-B.sum(0, keepdim=True), B])
            f = eye[0] - B @ A[:, 0]
            A = torch.cat([A, eye[:1] * 0])
            B = torch.cat([B, eye[:, :1] * 0], 1)
        else:
            B = torch.linalg.inv(M / s[:, None])
            f = B @ (center / s)
        assert (B @ A + f[:, None] - eye).abs().max() < 1e-9
        bank.append((A, B, f))
    return tuple(torch.stack(z) for z in zip(*bank, strict=True))


def relay(X, params, ends):
    A, B, f = params
    states = X[:-2].reshape(5, 5, 16, 33)
    z = states @ A.mT
    assert z.abs().max() < 0.951
    price = boundary(Q0 + DQ * z)
    lo, hi = ends
    for k, bits in enumerate((16, 24)):
        price[k] = (price[k] * 2**bits).round() / 2**bits
        levels = 2**bits - 1
        a = (price[k + 2] - lo) / (hi - lo)
        price[k + 2] = lo + (hi - lo) * (a * levels).round() / levels
    back = invert_quotes(price)
    recovered = (back @ B.mT + f[:, None, :]).flatten(0, 1)
    target = X[-2:, :, 1:]
    levels = target.new_tensor([65535, 16777215])[:, None, None]
    plain = (target * levels).round() / levels
    reduced = torch.cat([1 - plain.sum(-1, keepdim=True), plain], -1)
    return torch.cat([recovered, reduced])


def chain(seed, L):
    k = load_kernel()
    g = torch.Generator().manual_seed(seed)
    raw = 0.6 * torch.randn((16, 8), dtype=DT, generator=g)
    times = 0.05 + 1.45 * torch.rand((16, L), dtype=DT, generator=g)
    sym = torch.randint(-1, 2, (16, L), generator=g)
    rel = torch.rand((16, L), dtype=DT, generator=g)
    index = torch.tensor([31, *range(31), 32])
    P, F, E = [], [], []
    for i, u in enumerate(raw):
        c = k.DifferentiableRenewalCell(u, 31)
        t, s, r = times[i], sym[i], rel[i]
        M = c.transition(t, s, r)
        assert M.min() > -1e-12
        P.append(M[:, index][:, :, index])
        F.append(c.features(s, r)[:, index])
        q = c.generator(s, r)
        h = c.event_rates(s, r)
        aug = torch.cat([torch.cat([q, h[:, :, None]], -1), q.new_zeros(L, 1, 34)], 1)
        obs = torch.matrix_exp(t[:, None, None] * aug)[:, index, -1]
        direct = c.expected_events(c.initial().expand(L, -1), t, s, r)
        assert (obs[:, 16] - direct).abs().max() < 1e-12
        E.append(obs)
    return [torch.stack(m, 1) for m in (P, F, E)]


def result(seed, L):
    P, F, E = chain(seed, L)
    params = operators()
    ends = boundary(torch.tensor([Q0 - DQ, Q0 + DQ], dtype=DT))
    names = [name + "_" + sc for sc in SCHEMES for name in NAMES] + [
        "linear32_16",
        "linear32_24",
    ]
    sizes = len(names)
    ref = torch.zeros((16, 33), dtype=DT)
    ref[:, 16] = 1
    X = ref.expand(sizes, -1, -1)
    trace = []
    path = X.new_zeros((sizes, 16))
    bounds = X.new_zeros(16)
    max_factor = 0.0
    for j, (m, y, e) in enumerate(zip(P, F, E, strict=True)):
        path = path + ((X - ref) * e).sum(-1)
        ref = (ref[:, None, :] @ m).squeeze(1)
        before = (X.unsqueeze(-2) @ m).squeeze(-2)
        # Safe row renormalization removes only accumulated transition roundoff.
        assert (ref.sum(-1) - 1).abs().max() < 1e-10
        assert (before.sum(-1) - 1).abs().max() < 1e-10
        ref = ref / ref.sum(-1, keepdim=True)
        before = before / before.sum(-1, keepdim=True)
        z = relay(before, params, ends)
        X = simplex(z)
        diff = X - ref
        dob = 0.5 * torch.cdist(m, m, p=1).amax((-2, -1))
        bounds = 1 + dob * bounds
        max_factor = max(max_factor, float(bounds.max()))
        trace.append(
            dict(
                negative=(z.amin(-1) < -1e-10).sum(-1),
                raw=z.amin((-2, -1)),
                L1=diff.abs().sum(-1).amax(-1),
                feature=(diff.unsqueeze(-2) @ y).abs().amax((-3, -2, -1)),
                events=path.abs().amax(-1),
                one_step=(X - before).abs().sum(-1).amax(-1),
            )
        )
    rows = {}
    for i, name in enumerate(names):
        record = {}
        for key in trace[0]:
            v = torch.stack([step[key][i] for step in trace])
            if key == "negative":
                record[key] = int(v.sum())
            elif key == "raw":
                record[key] = float(v.min())
            else:
                record[key] = [float(v.max()), float(v[-1])]
        rows[name] = record
    return dict(
        seed=seed,
        length=L,
        chains=16,
        factor=max_factor,
        hash=sha256(P.numpy().tobytes()).hexdigest(),
        rows=rows,
    )


def main():
    with torch.no_grad():
        trails = [result(69131, 16), result(69201, 128)]
        a, b = boundary(torch.tensor([Q0 - DQ, Q0 + DQ], dtype=DT))
        widths = {
            str(n): math.ceil(
                math.log2(1 + round(float(b) * 2**n) - round(float(a) * 2**n))
            )
            for n in (16, 24)
        }
    src = [
        "grid_obs.py",
        "grid_feedback.py",
        "grid_trials.py",
        "quote_inverse.py",
        "pair_clock.py",
        "../quotes.py",
        "abandonment.py",
    ]
    return dict(
        source={f: sha256(Path(f).read_bytes()).hexdigest() for f in src},
        kernel=PIN,
        torch=str(torch.__version__),
        widths=widths,
        trials=trails,
    )


if __name__ == "__main__":
    print(json.dumps(main(), separators=(",", ":"), allow_nan=False))
