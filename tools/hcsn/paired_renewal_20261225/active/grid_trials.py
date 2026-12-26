"""Pinned renewal experiment, real conditional event and feature operators."""

from hashlib import sha256
from types import ModuleType
from pathlib import Path
import torch
import json
from grid_obs import catalog, Wire
from peer_eight import get, OLD, STAGE

PIN = "0439cf12f4519c29b1b079adb2ebc66eb86a252c59a2754770acc58ed5cff0e9"
BITS = (16, 24, 32, 40, None)
DT = torch.float64


def load_kernel():
    code = get(OLD, STAGE + "joint_kernel.py")
    if sha256(code).hexdigest() != PIN:
        raise ValueError("unexpected research kernel")
    module = ModuleType("frozen_joint")
    exec(compile(code, STAGE + "joint_kernel.py", "exec"), module.__dict__)
    return module


def fixtures():
    k = load_kernel()
    g = torch.Generator().manual_seed(69131)
    cells = 0.6 * torch.randn((16, 8), dtype=DT, generator=g)
    times = 0.05 + 1.45 * torch.rand((16, 16), dtype=DT, generator=g)
    symbols = torch.randint(-1, 2, (16, 16), generator=g)
    rel = torch.rand((16, 16), dtype=DT, generator=g)
    states = []
    sensors = []
    scale = []
    history = []
    n = 31
    index = torch.tensor([n, *range(n), n + 1])
    with torch.no_grad():
        for idx, raw in enumerate(cells):
            c = k.DifferentiableRenewalCell(raw, n)
            mass = c.initial()
            t = times[idx]
            s = symbols[idx]
            r = rel[idx]
            P = c.transition(t, s, r)
            obs = c.features(s, r)
            law = c.law(s, r)
            unscaled = c.generator(s, r)
            # b,sigma,drift and all reset lengths change together.
            scaled = {
                key: q if key == "recovery_rate" else q * 1.01 for key, q in law.items()
            }
            delta = k.generator_from_physical(scaled, n) - unscaled
            scale.append(float(delta.abs().max()))
            event = c.expected_events(
                torch.eye(n + 2, dtype=DT)[None, :, :],
                t[:, None],
                s[:, None],
                r[:, None],
            )
            assert event.shape == (16, n + 2)
            views = torch.cat([obs, event[:, :, None], P], -1)
            if not idx:
                for a in [
                    mass,
                    torch.eye(n + 2, dtype=DT)[n],
                    torch.eye(n + 2, dtype=DT)[n + 1],
                ]:
                    states.append(a)
                    sensors.append(views[0])
            for j in range(16):
                mass = mass @ P[j]
                states.append(mass)
                sensors.append(views[(j + 1) % 16])
            history.append(float((P.sum(-1) - 1).abs().max()))
    X = torch.stack(states)[:, index]
    Y = torch.stack(sensors)[:, index]
    assert X.shape == (259, 33) and Y.shape == (259, 33, 46)
    summ = dict(
        seed=69131,
        scale=max(scale),
        generator_stochastic_error=max(history),
        state_sum=float((X.sum(-1) - 1).abs().max()),
        minimum=float(X.min()),
        fixture=sha256(X.numpy().tobytes() + Y.numpy().tobytes()).hexdigest(),
    )
    return X, Y, summ


def largest(x):
    return float(x.detach().abs().max())


def metrics(error, views):
    values = (error[:, None, :] @ views).squeeze(1)
    return dict(
        L1=largest(error.abs().sum(-1)),
        Linf=largest(error),
        features=largest(values[:, :12]),
        events=largest(values[:, 12]),
        next_L1=largest(values[:, 13:].abs().sum(-1)),
    )


def diagnose(matrix, X=None, Y=None):
    w = Wire(matrix)
    u, d, vh = torch.linalg.svd(w.core, full_matrices=False)
    floor = torch.finfo(d.dtype).eps * max(w.core.shape) * d[0]
    inv = w.inverse()
    # Lift a normalised right singular direction to two disjoint probabilities.
    v = vh[-1]
    full = torch.cat([-v.sum().reshape(1), v])
    pair = torch.stack([full.relu(), (-full).relu()])
    pair = pair / pair.sum(1, keepdim=True)
    assert float((pair[0] - pair[1]).abs().sum()) > 1.999999999
    summary = dict(
        channels=len(matrix),
        lo=float(d[-1]),
        hi=float(d[0]),
        floor=float(floor),
        rank=int((d > floor).sum()),
        condition=float(d[0] / d[-1]) if d[-1] > floor else None,
        pair_L1=float((pair[0] - pair[1]).abs().sum()),
        pair_signal_gap=largest(w.core @ (pair[0, 1:] - pair[1, 1:])),
        pair_price_gap=largest(w.send(pair).diff(dim=0)),
        pair_mass=pair.tolist(),
        tests={},
    )
    if matrix.shape[0] + 1 == matrix.shape[1] and matrix[:, 0].abs().max() == 0:
        M = matrix[:, 1:]
        summary["dominance"] = float((2 * M.diag().abs() - M.abs().sum(-1)).min())
        if summary["dominance"] > 0:
            summary["inverse_row_norm"] = float(torch.linalg.inv(M).abs().sum(-1).max())
    for bits in BITS:
        code = w.send(pair, bits)
        stat = dict(
            equal=bool(torch.equal(code[0], code[1])),
            changed=int((code[0] != code[1]).sum()),
            witness_L1=largest((w.receive(code, inv) - pair).abs().sum(-1)),
        )
        if X is not None:
            z = w.receive(w.send(X, bits), inv)
            error = z - X
            stat.update(
                all=metrics(error, Y),
                history=metrics(error[3:], Y[3:]),
                minimum=float(z.min()),
                bad=int((z.min(-1).values < -1e-10).sum()),
            )
        summary["tests"][str(bits)] = stat
    return summary


def diff_check(matrix):
    gen = torch.Generator().manual_seed(69131)
    draw = lambda: torch.randn((1, matrix.shape[1]), generator=gen, dtype=DT)
    w = Wire(matrix)
    v = w.inverse()
    x = draw().requires_grad_()
    a = draw()
    t = draw()

    def loss(q, send=True):
        m = q.softmax(-1)
        if send:
            m = w.receive(w.send(m), v)
        return (m.sin() * a).sum()

    def derivatives(send):
        value = loss(x, send)
        grad = torch.autograd.grad(value, x, create_graph=True)[0]
        hvp = torch.autograd.grad((grad * t).sum(), x)[0]
        return value.detach(), grad.detach(), hvp.detach()

    val, grad, hvp = derivatives(True)
    base, dg, dh = derivatives(False)
    # Independently differentiate the linear decoder and the softmax.
    with torch.no_grad():
        m = x.softmax(-1)
        dr = m * (t - (m * t).sum())
        dr0 = (v @ w.core) @ dr[:, 1:].T
        direct = (torch.cat([-dr0.sum().reshape(1, 1), dr0]).T * m.cos() * a).sum()
        pred = (grad * t).sum()
        eps = 1e-4
        fd = (loss(x + eps * t) - loss(x - eps * t)) / (2 * eps)
    return dict(
        value=largest(val - base),
        grad=largest(grad - dg),
        hvp=largest(hvp - dh),
        direction=float(pred),
        matrix=largest(pred - direct),
        fd=largest(pred - fd),
        step=eps,
    )


def main():
    X, Y, detail = fixtures()
    src = [
        "grid_obs.py",
        "grid_trials.py",
        "peer_eight.py",
        "quote_inverse.py",
        "pair_clock.py",
        "abandonment.py",
        "../quotes.py",
    ]
    data = dict(
        source={k: sha256(Path(k).read_bytes()).hexdigest() for k in src},
        kernel=PIN,
        torch=str(torch.__version__),
        sample=detail,
        rows={},
        grad={},
    )
    for n in (32, 64, 128):
        rows = {}
        for kind, m in catalog(n).items():
            rows[kind] = diagnose(m, X, Y) if n == 32 else diagnose(m)
            if kind == "blend":
                data["grad"][str(n)] = diff_check(m)
        data["rows"][str(n)] = rows
    return data


if __name__ == "__main__":
    print(json.dumps(main(), allow_nan=False, separators=(",", ":")))
