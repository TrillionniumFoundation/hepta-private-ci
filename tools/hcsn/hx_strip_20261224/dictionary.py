"""Reduce center storage with kernel projection, restricted refitting, and signed row quantization."""

import json

import torch
from torch.nn.functional import one_hot

from balance import Innovations
from holdout import arrays, features, metrics, geometry
from review import rows


def rbf(a, b):
    return torch.exp(-0.5 * geometry(a, b)[1])


def encode(r, mode):
    encoder = Innovations("dual", 8) if mode == "white_dual" else None
    xs = [[] for _ in range(3)]
    for group in r["views"].values():
        a, b, c = (features(encoder, mode, x) for x in group)
        m = a.mean(0)
        s = (a - m).square().sum(1).mean().sqrt()
        for dest, x in zip(xs, (a, b, c)):
            dest.append((x - m) / s * 0.5)
    return [torch.cat(x, 1) for x in xs]


def pivots(K, limit):
    # Maximum remaining RKHS residual, with the smallest training index breaking ties.
    diag = K.diag().clone()
    L = K.new_empty((limit, len(K)))
    chosen = []
    for i in range(limit):
        k = int(diag.argmax())
        if diag[k] < 1e-12:
            raise ArithmeticError("rank loss")
        chosen.append(k)
        L[i] = (K[k] - L[:i, k] @ L[:i]) / diag[k].sqrt()
        diag -= L[i].square()
        diag[k] = 0.0
    if len(set(chosen)) != limit or diag.min() < -1e-9:
        raise ArithmeticError("Cholesky diagonal")
    return chosen, L.T


def quantize(x, bits):
    scale = (x.abs().amax(1) / (2 ** (bits - 1) - 1)).float()
    if (scale <= 0).any():
        raise ValueError("zero scale")
    code = (x / scale.double()[:, None]).round().long()
    limit = 2 ** (bits - 1) - 1
    if code.abs().max() > limit:
        raise ArithmeticError("saturation")
    if bits == 16:
        code = code.to(torch.int16)
        size = code.numel() * 2
    elif bits == 12:
        shift = code + 2047
        a, b = shift[:, ::2], shift[:, 1::2]
        packed = torch.stack([a % 256, (a >> 8) + 16 * (b % 16), b >> 4], -1).to(torch.uint8)
        size = packed.numel()
        lo, mid, hi = packed.long().unbind(2)
        code = torch.stack([lo + 256 * (mid % 16), (mid >> 4) + 16 * hi], -1).flatten(1) - 2047
    elif bits == 8:
        code = code.to(torch.int8)
        size = code.numel()
    elif bits == 4:
        # Pack sign-offset 4-bit values in pairs, then decode from the packed representation.
        pair = (code + 7).to(torch.uint8)
        packed = pair[:, ::2] * 16 + pair[:, 1::2]
        size = packed.numel()
        code = torch.stack([packed >> 4, packed % 16], -1).flatten(1).long() - 7
    else:
        raise ValueError(bits)
    return code.double() * scale.double()[:, None], size + len(scale) * 4


def assess(value, target, r):
    gap = abs(value - target)
    if not value.isfinite().all():
        raise ArithmeticError("nonfinite compressed score")
    changed = value.argmax(1) != target.argmax(1)
    return dict(
        max_error=float(gap.max()),
        rmse=float(gap.square().mean().sqrt()),
        changed=int(changed.sum()),
        **metrics(value.argmax(1), r)
    )


@torch.no_grad()
def trial(r, mode):
    x, _, query = encode(r, mode)
    y = one_hot(r["y"], 6).double() - 1 / 6
    K = rbf(x, x)
    n = len(x)
    eye = torch.eye(n, dtype=K.dtype)
    w = torch.linalg.solve(K + 0.1 * eye, y)
    q = rbf(query, x)
    original = q @ w
    baseline = metrics(original.argmax(1), r)
    want = next(v for v in rows("holdout") if v.get("mode") == mode)["fixed"]
    if baseline["pred"] != want["pred"]:
        raise ArithmeticError("reference prediction")
    ix, L = pivots(K, 768)
    panel = []
    for k in [48, 96, 192, 384, 768, n]:
        centers = x[ix[:k]] if k < n else x
        if k < n:
            A = L[:, :k]
            R = A[ix[:k]]
            if abs(R.triu(1)).max() > 1e-10:
                raise ArithmeticError("pivot order")
            R = R.tril()

            def convert(v):
                return torch.linalg.solve_triangular(R.T, v, upper=True)

            projected = convert(A.T @ w)
            limited = convert(torch.linalg.solve(A.T @ A + 0.1 * eye[:k, :k], A.T @ y))
            scores = q[:, ix[:k]] @ projected
            residual = K - A @ A.T
            norm = ((residual @ w) * w).sum(0).clamp_min(0).sqrt()
            rep = torch.linalg.solve_triangular(R, q[:, ix[:k]].T, upper=False)
            distance = (1 - rep.square().sum(0)).clamp_min(0).sqrt()
            bound = distance[:, None] * norm
            if (abs(scores - original) > bound + 1e-8).any():
                raise ArithmeticError("RKHS bound")
            info = dict(projected=assess(scores, original, r), max_bound=float(bound.max()))
        else:
            limited = w
            info = {}
        actual = rbf(query, centers) @ limited
        item = dict(
            count=k,
            bytes_fp64=(centers.numel() + limited.numel()) * 8,
            refit=assess(actual, original, r),
            **info
        )
        for b in [4, 8, 12, 16]:
            restored, size = quantize(centers, b)
            weight = limited.float().double()
            rounded = rbf(query, restored) @ weight
            # Uniform per-logit error using the maximum RBF gradient e^-1/2.
            ub = ((restored - centers).norm(dim=1) @ weight.abs()) * torch.exp(
                torch.tensor(-0.5, dtype=torch.double)
            )
            ub += (weight - limited).abs().sum(0)
            if (abs(rounded - actual) > ub + 1e-9).any():
                raise ArithmeticError("quantization bound")
            item["int" + str(b)] = dict(
                bytes=size + 4 * limited.numel(),
                error_bound=float(ub.max()),
                observed_vs_refit=float(abs(rounded - actual).max()),
                **assess(rounded, original, r)
            )
        panel.append(item)
    return dict(mode=mode, shape=list(x.shape), baseline=baseline, panel=panel)


if __name__ == "__main__":
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    sample = arrays()
    print(json.dumps([trial(sample, m) for m in ("raw", "white_dual")], allow_nan=False, indent=2))
