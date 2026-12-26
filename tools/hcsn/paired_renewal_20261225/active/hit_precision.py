"""Observe real-valued discounted exits, quantify code collisions at extreme drift."""

import time, torch, hashlib
from dual_hit import rates, moments, midpoint, recover, law, interior, DISCOUNT
from quotes import boundary, Q0, DQ
from abandonment import quotes_to_coordinates


def digest(t):
    return hashlib.sha256(t.detach().cpu().contiguous().numpy().tobytes()).hexdigest()


def matrix(mu, s, b, m):
    n = m.size(1) + 1
    dx = 2 * b / n
    l = 0.5 * ((s / dx).square() - mu / dx)
    r = 0.5 * ((s / dx).square() + mu / dx)
    eye = torch.eye(n - 1, dtype=m.dtype, device=m.device)
    mat = (
        (l + r + DISCOUNT)[:, None, None] * eye
        - torch.diag_embed(l[:, None].expand(-1, n - 2), -1)
        - torch.diag_embed(r[:, None].expand(-1, n - 2), 1)
    )
    rhs = torch.stack([r[:, None] * eye[-1], l[:, None] * eye[0]], -1)
    sol = torch.linalg.solve(mat, rhs)
    return (m[:, None, :] @ sol).squeeze(1)


def marks(nums):
    return [
        (float(q.median()), float(q.quantile(0.99)), float(q.max()))
        if q.numel()
        else None
        for q in nums
    ]


def assess(H, w, mu, s, b, center):
    n = w.size(-1) + 1
    if center:
        z = midpoint(H, n)
        valid = interior(H) & torch.isfinite(z).all(-1) & (z[..., 1] > z[..., 0].abs())
        err = (moments(z, w)[0] - H.log()).abs().amax(-1)
        valid &= err < 1e-10
    else:
        z, valid, err = recover(H, w)
    pars = law(z, b, n)
    x, y = pars.unbind(-1)
    ok = valid & torch.isfinite(pars).all(-1)
    domain = (x.abs() <= 1.1) & (y >= 0.35) & (y <= 0.8)
    violation = (x.abs() > 1.1 + 1e-9) | (y < 0.35 - 1e-9) | (y > 0.8 + 1e-9)
    return dict(
        invalid=int((~interior(H)).sum()),
        failed=int((~ok & interior(H)).sum()),
        valid=int(ok.sum()),
        outside=int((ok & ~domain).sum()),
        outside_1e9=int((ok & violation).sum()),
        abs_error=marks([(x - mu).abs()[ok], (y - s).abs()[ok]]),
        residual=float(err[ok].max()) if ok.any() else None,
    )


def sync(device):
    if device == "cuda":
        torch.cuda.synchronize()
    return time.perf_counter()


def sample(n, size, kind):
    gen = torch.Generator().manual_seed(71413 + n)

    def u(*d):
        return torch.rand(*d, dtype=torch.float64, generator=gen)

    mu = 2.2 * u(size) - 1.1
    s = 0.35 + 0.45 * u(size)
    b = 0.8 + 0.4 * u(size)
    w = u(size, n - 1)
    if kind == "point":
        w.zero_().scatter_(1, torch.randint(n - 1, (size, 1), generator=gen), 1.0)
    if kind == "center":
        w.zero_()[:, n // 2 - 1] = 1
    if kind == "extreme":
        assert size % 8 == 0
        j = torch.arange(size)
        mu = torch.where(j % 2 == 0, -torch.ones_like(mu), torch.ones_like(mu)) * 1.1
        s.fill_(0.35)
        b = torch.where(
            (j // 2) % 2 == 0, torch.zeros_like(b) + 0.8, torch.zeros_like(b) + 1.2
        )
        w.zero_().scatter_(1, ((j // 4) % 2 * (n - 2))[:, None], 1.0)
    w /= w.sum(-1, keepdim=True)
    return mu, s, b, w


def run(device="cpu", size=4096):
    torch.set_num_threads(1)
    rows = []
    for n in (32, 64, 128):
        for kind in ("dense", "point", "center", "extreme"):
            cpu = sample(n, size, kind)
            meta = [digest(x) for x in cpu]
            mu, s, b, w = [x.to(device) for x in cpu]
            start = sync(device)
            z = rates(mu, s, b, n)
            logp, j = moments(z, w)
            obs = logp.exp()
            assert (
                (j[:, 0, 0] > 0).all()
                and (j[:, 1, 0] < 0).all()
                and (j[:, :, 1] < 0).all()
                and interior(obs).all()
            )
            price = boundary(Q0 + DQ * 0.95 * (2 * obs - 1))
            ends = boundary(price.new_tensor([Q0 - DQ, Q0 + DQ]))
            t1 = sync(device)
            tests = {}
            codes = {}
            for bits in ("direct", None, 16, 24):
                if bits == "direct":
                    h = obs
                else:
                    p = price
                    if bits:
                        levels = 2**bits - 1
                        a = (price - ends[0]) / (ends[1] - ends[0])
                        code = (a * levels).round()
                        p = ends[0] + code * ((ends[1] - ends[0]) / levels)
                        codes[str(bits)] = dict(
                            sha=digest(code.to(torch.int64)),
                            min=int(code.min()),
                            max=int(code.max()),
                        )
                    h = (quotes_to_coordinates(p) / 0.95 + 1) / 2
                tests[str(bits)] = assess(h, w, mu, s, b, kind == "center")
            t2 = sync(device)
            m = min(size, 128)
            ref = matrix(mu[:m], s[:m], b[:m], w[:m])
            gap = float((ref - obs[:m]).abs().max())
            assert gap < 1e-10
            rows.append(
                dict(
                    n=n,
                    kind=kind,
                    size=size,
                    hash=meta,
                    quote=codes,
                    minimum=float(obs.min()),
                    maximum=float(obs.max()),
                    linear_gap=gap,
                    check_size=m,
                    seconds=[t1 - start, t2 - t1, sync(device) - t2],
                    tests=tests,
                )
            )
            print(n, kind, tests["direct"]["valid"], tests["24"]["valid"], flush=True)
    return dict(
        rows=rows, torch=str(torch.__version__), device=device, discount=DISCOUNT
    )
