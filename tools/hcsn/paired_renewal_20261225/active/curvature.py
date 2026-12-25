"""Eliminate latent normal draws; compare complete and observed terminal curvature."""

from pathlib import Path
import json
import numpy as np
from scipy.special import ndtr, log_ndtr
import torch
from latent import scan, TAU, ROOT, DIM, sample, objective, torch_loss


def ratios(t, p, q):
    pdf = np.exp(-0.5 * t * t) / ROOT

    def mills(a, b):
        r = np.divide(pdf, b, out=np.zeros_like(b), where=b > 0)
        mask = b < 1e-200
        if mask.any():
            s = a[mask]
            r[mask] = np.exp(-0.5 * s * s - np.log(ROOT) - log_ndtr(s))
        return r

    return mills(t, p), mills(-t, q)


def details(data, w, kind):
    X, d, y = data
    t = X @ w / TAU
    p, q = ndtr(t), ndtr(-t)
    prob, prev, match, tail = scan(p, q, d, y)
    weight = tail / prob[:, None]
    score = weight * (match - prev[:, :-1]) * np.exp(-0.5 * t * t) / (ROOT * TAU)
    row = X.reshape(-1, len(w))
    g = len(w) * w - row.T @ score.ravel()
    loss = 0.5 * len(w) * (w @ w) - np.log(prob).sum()
    if kind == "lbfgs":
        return loss, g
    pos, neg = ratios(t, p, q)
    yes = match * p * weight
    no = prev[:, :-1] * q * weight
    h = len(w) * np.eye(len(w))
    if kind == "probit":
        omega = (yes * pos * (t + pos) + no * neg * (neg - t)) / TAU**2
        if omega.min() < -1.0e-10:
            raise ArithmeticError("convexity")
        H = h + row.T @ (omega.reshape(-1, 1) * row)
    elif kind == "newton":
        # Matrix-vector multiplication by the dense per-record temporal Hessian.
        # The off-diagonal part is rank one on each strict triangle.
        s = score[..., None]
        b = neg[..., None] / TAU
        left = s * X
        right = b * X
        before = np.cumsum(left, axis=1) - left
        after = np.cumsum(right[:, ::-1], axis=1)[:, ::-1] - right
        action = (
            s * (left.sum(1, keepdims=True) + after)
            + b * before
            + (s * t[..., None] / TAU) * X
        )
        H = h + row.T @ action.reshape(-1, len(w))
    else:
        raise ValueError(kind)
    return loss, g, (H + H.T) * 0.5, yes, no


def auxiliary(data, w, yes, no):
    a = data[0] @ w / TAU
    return 0.5 * len(w) * (w @ w) - (yes * log_ndtr(a) + no * log_ndtr(-a)).sum()


def step(data, w, kind):
    loss, g, H, positive, negative = details(data, w, kind)
    damp = 0.0
    if kind == "newton":
        eig = np.linalg.eigvalsh(H)
        damp = max(0.0, max(float(len(w)), 0.05 * eig[-1]) - eig[0])
        H.flat[:: len(w) + 1] += damp
        base = loss
    else:
        base = auxiliary(data, w, positive, negative)
    delta = np.linalg.solve(H, g)
    descent = delta @ g
    if descent < 0:
        raise ArithmeticError("ascent")
    for j in range(36):
        f = 2.0 ** (-j)
        candidate = w - f * delta
        after = (
            objective(data, candidate)
            if kind == "newton"
            else auxiliary(data, candidate, positive, negative)
        )
        if after <= base - 1e-4 * f * descent + 1e-11:
            return candidate, dict(backtracks=j, damping=damp, decrease=base - after)
    raise ArithmeticError("unaccepted step")


def audit():
    rng = np.random.default_rng(1782)
    axis = rng.normal(size=DIM)
    axis /= np.linalg.norm(axis)
    data = sample(rng, 257, 12, axis)
    results = []
    for k in [0.0, 0.25, 0.85, 1.0]:
        w = k * axis + (1 - k) * rng.normal(size=DIM) / np.sqrt(DIM)
        t = torch.tensor(w, requires_grad=True)
        inp = tuple(map(torch.from_numpy, data))
        Href = torch.autograd.functional.hessian(lambda a: torch_loss(inp, a), t)
        (gref,) = torch.autograd.grad(torch_loss(inp, t), t)
        row = {}
        for kind in ["newton", "probit"]:
            loss, g, H, yes, no = details(data, w, kind)
            assert abs(loss - objective(data, w)) < 1.0e-10
            if kind == "probit":

                def target(t):
                    a = inp[0] @ t / TAU
                    return (
                        0.5 * len(w) * t.square().sum()
                        - (
                            torch.from_numpy(yes) * torch.special.log_ndtr(a)
                            + torch.from_numpy(no) * torch.special.log_ndtr(-a)
                        ).sum()
                    )

                href = torch.autograd.functional.hessian(target, t)
                (grad,) = torch.autograd.grad(target(t), t)
            else:
                href, grad = Href, gref
            eg = max(np.max(np.abs(g - grad.numpy())), np.max(np.abs(g - gref.numpy())))
            eh = np.max(np.abs(H - href.numpy()))
            if max(eg, eh) > 1e-7:
                raise ArithmeticError((kind, eg, eh))
            result, info = step(data, w, kind)
            assert objective(data, result) <= loss + 1.0e-9
            row[kind] = dict(
                gradient=eg, hessian=eh, min_eigen=np.linalg.eigvalsh(H)[0], **info
            )
        observed = details(data, w, "newton")[2]
        complete = details(data, w, "probit")[2]
        row["missing_min_eigen"] = np.linalg.eigvalsh(complete - observed)[0]
        if row["missing_min_eigen"] < -1e-8:
            raise ArithmeticError("missing information")
        print(k, row, flush=True)
        results.append(row)
    return results


if __name__ == "__main__":
    Path("curvature.json").write_text(
        json.dumps(audit(), indent=2, allow_nan=False) + "\n"
    )
