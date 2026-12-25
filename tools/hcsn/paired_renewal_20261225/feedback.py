"""Contractive pressure and partial phase refresh. Exact one-frame transport."""

import math
import torch

from paired import CENTER, SCALE, CURVE, RHO, decode, speed


def loop(x, table, state=None, feedback=0.25, retain=0.75):
    if x.ndim != 3 or x.size(1) < 1 or not 0 <= retain <= 1:
        raise ValueError("bad trajectory or refresh probability")
    z = x[:, 0] * 0
    if state is None:
        dc, ac, c, s = z, z, z + 1, z
    else:
        dc, ac, c, s = state
        if any(t.shape != z.shape for t in state):
            raise ValueError("state shape")
    output = []
    for drive in x.unbind(1):
        v = speed(drive + feedback * dc, table)
        angle = 2 * math.pi * v
        co, si = torch.cos(angle), torch.sin(angle)
        # Real and imaginary parts of the advected first Fourier mode.
        r, t = c * co - s * si, c * si + s * co
        dc = 0.5 * dc + v - 0.5
        ac = 0.5 * ac + (RHO / (2 * math.pi)) * (t - s)
        output.append(torch.cat((dc + ac, dc - ac), -1))
        c, s = (1 - retain) + retain * r, retain * t
    return torch.stack(output, 1), (dc, ac, c, s)


def direct_jvp(x, dx, table, feedback=0.25, retain=0.75):
    """Forward directional derivative with independent polynomial evaluation."""
    z = torch.zeros_like(x[:, 0])
    m, c, s, dm, dc, ds, da = z, z + 1, z, z, z, z, z
    derivs = []
    for u, du in zip(x.unbind(1), dx.unbind(1)):
        q = (CENTER - SCALE * (u + feedback * m)) * 200
        i = q.floor().long().clamp(0, 59)
        f = q.clamp(0, 60) - i
        a, b, d, e = (table[i, 4:] - table[i, :4]).unbind(-1)
        g = a + b * f + d * f**2 + e * f**3
        v = g.relu() ** 2
        slope = (b + 2 * d * f + 3 * e * f**2) * (-200 * SCALE)
        dv = 2 * g.relu() * slope * (du + feedback * dm) * ((q > 0) & (q < 60))
        co, si = torch.cos(2 * math.pi * v), torch.sin(2 * math.pi * v)
        r, t = c * co - s * si, c * si + s * co
        dr = co * dc - si * ds - 2 * math.pi * t * dv
        dt = si * dc + co * ds + 2 * math.pi * r * dv
        da = 0.5 * da + (RHO / (2 * math.pi)) * (dt - ds)
        dm = 0.5 * dm + dv
        derivs.append(torch.cat((dm + da, dm - da), -1))
        m = 0.5 * m + v - 0.5
        c, s, dc, ds = 1 - retain + retain * r, retain * t, retain * dr, retain * dt
    return torch.stack(derivs, 1)


def bounds():
    # Positive real envelope per cubic via its Bernstein control polygon.
    L = 0
    for row in CURVE["pieces"]:
        a, b, c, d = [p - q for p, q in zip(row[4:], row[:4])]
        peak = max(0, a, a + b / 3, a + (2 * b + c) / 3, a + b + c + d)
        L = max(
            L,
            2 * peak * 200 * SCALE * max(abs(k) for k in (b, b + c, b + 2 * c + 3 * d)),
        )
    k = 0.5 + 0.25 * L
    if k >= 1:
        raise ArithmeticError("DC contraction lost")
    M = L / (1 - k)
    V = L * (1 + 0.25 * M)
    Z = 2 * math.pi * 0.75 / (1 - 0.75) * V
    A = 2 * RHO * (V + Z / math.pi)
    return dict(L=L, contraction=k, dc=M, v=V, fourier=Z, ac=A, wire=M + A)


def check_feedback(device):
    import time

    torch.set_num_threads(1)
    gpu = device == "cuda"
    if gpu and (
        not torch.cuda.is_available() or "T4" not in torch.cuda.get_device_name(0)
    ):
        raise RuntimeError("T4 required for this experiment")
    records = []

    def tick():
        if gpu:
            torch.cuda.synchronize()
        return time.perf_counter()

    for frames, batch in [(17, 3), (128, 16), (512, 4)]:
        rng = torch.Generator().manual_seed(20261225 + frames)
        inp = torch.randn(batch, frames, 12, generator=rng, dtype=torch.float64) * 0.4
        dx = torch.randn(inp.shape, generator=rng, dtype=inp.dtype)
        w = torch.randn((batch, frames, 24), generator=rng, dtype=inp.dtype)
        for precision in [torch.float64, torch.float32]:
            x, d, y = [t.to(device, precision) for t in (inp, dx, w)]
            tab = torch.tensor(CURVE["pieces"], device=device, dtype=precision)
            x.requires_grad_()
            begin = tick()
            out, end = loop(x, tab)
            (grad,) = torch.autograd.grad((out * y).sum(), x)
            elapsed = tick() - begin
            with torch.no_grad():
                tangent = direct_jvp(x, d, tab)
                a, b = (grad * d).double().sum(), (tangent * y).double().sum()
                split = frames // 2
                front, carry = loop(x[:, :split], tab)
                back, _ = loop(x[:, split:], tab, carry)
                m = sum(out.chunk(2, -1)) / 2
                prev = torch.cat((torch.zeros_like(m[:, :1]), m[:, :-1]), 1)
                err = float((speed(x + 0.25 * prev, tab) - decode(out)).abs().max())
                chunk = float((out - torch.cat((front, back), 1)).abs().max())
                scaled = float(abs(a - b) / (1 + (tangent * y).abs().double().sum()))
                gain = float(tangent.abs().max() / d.abs().max())
                tol = 3e-11 if precision == torch.float64 else 5e-5
                if not (
                    err < tol
                    and chunk < tol
                    and scaled < tol
                    and gain < bounds()["wire"]
                    and float(out.abs().max()) <= 1 + tol
                    and float(grad.abs().max()) > 0
                ):
                    raise ArithmeticError((frames, err, chunk, scaled, gain))
                records.append(
                    dict(
                        dtype=str(precision),
                        frames=frames,
                        batch=batch,
                        primal_device=str(out.device),
                        grad_device=str(grad.device),
                        full_reverse_seconds=elapsed,
                        adjoint_scaled=scaled,
                        gain=gain,
                        speed_max=err,
                        chunk_max=chunk,
                    )
                )
    return dict(
        torch=torch.__version__,
        device=torch.cuda.get_device_name(0) if gpu else "CPU",
        bounds=bounds(),
        records=records,
    )


if __name__ == "__main__":
    import json

    print(json.dumps(check_feedback("cpu"), indent=2))
