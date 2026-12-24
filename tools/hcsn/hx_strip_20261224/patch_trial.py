"""Spatial and precision controls for one-shot boundary encoders on the same MNIST split."""

import hashlib
import json
import math
import random
import time

import torch
import torch.nn.functional as F

# LOCAL
from mnist_trial import images, DATA, SEEDS_LARGE
from cuda_task import sync
from adjoint_suite import gaussian
from adjoint import FastNet, kernel

# PATCH
PATCH_ARMS = ["raw", "local", "boundary", "squash", "stack", "local_linear", "boundary_linear"]


def descriptor(x):
    # Fixed unsigned local contrasts, pooled in overlapping cells, sampled on 8 x 8 cells.
    image = x.reshape(-1, 1, 28, 28)
    dx = x.new_tensor([[-1, 0, 1], [-2, 0, 2], [-1, 0, 1]]) / 8
    angles = torch.arange(8, device=x.device, dtype=x.dtype) * (math.pi / 8)
    filters = angles.cos()[:, None, None] * dx + angles.sin()[:, None, None] * dx.T
    z = F.conv2d(image, filters[:, None], padding=1).abs()
    strongest = z.amax(1, keepdim=True)
    z = (z - 0.85 * strongest).relu()
    z = F.avg_pool2d(z, 6, 4, 3, count_include_pad=False)
    z = z / (0.0002 + z.square().sum(1, keepdim=True)).sqrt()
    return z.permute(0, 2, 3, 1).reshape(len(x), 8, 64)


@torch.no_grad()
def one_shot(name, seed, parts, ids):
    device = parts[0].device.type
    torch.manual_seed(seed)
    x, y, v, u, e, z = parts
    sync(device)
    base = 0
    if device == "cuda":
        torch.cuda.reset_peak_memory_stats()
        base = torch.cuda.memory_allocated()
    t0 = time.perf_counter()
    mode = name.removesuffix("_linear")
    use_boundary = mode in ("boundary", "stack")
    transport = FastNet().float().to(x.device).eval().transport if use_boundary else None

    def local(a):
        return torch.cat([descriptor(chunk) for chunk in a.split(2048)])

    def response(q):
        if use_boundary:
            p = torch.cat([transport(0.65 * chunk) for chunk in q.split(2048)])
            if mode == "stack":
                return torch.cat([p, q], -1)
            return p
        if mode == "squash":
            return torch.tanh(0.65 * q)
        return q

    if mode == "raw":

        def encode(a):
            return a.flatten(1)

        h = encode(x)
    else:
        a = local(x)
        sd, center = torch.std_mean(a, dim=(0, 1), correction=0)
        sd = sd.clamp_min(0.03)

        def encode(a):
            return response((local(a) - center) / sd).flatten(1)

        h = response((a - center) / sd).flatten(1)
        del a
    mu = h.mean(0)
    b = h - mu
    scale = b.square().sum(1).mean().sqrt()
    b = b / scale
    del h
    sync(device)
    feature_time = time.perf_counter() - t0
    Y = F.one_hot(y, 10).float()
    offset = Y.mean(0)
    Y = Y - offset
    linear = name.endswith("_linear")
    C = None if linear else b[ids]

    def design(q):
        return q if linear else gaussian(q, C)

    D = design(b)
    n = D.shape[1]
    reg = torch.eye(n, device=x.device, dtype=torch.double)
    if linear:
        reg *= 0.1
    else:
        reg = 0.1 * (gaussian(C.double(), C.double()) + 1e-4 * reg)
    normal = reg.clone()
    rhs = normal.new_zeros(n, 10)
    # Compute short partial dot products in FP32 and sum the blocks in FP64.
    for j in range(0, len(x), 1024):
        A = D[j : j + 1024]
        normal.add_((A.T @ A).double())
        rhs.add_((A.T @ Y[j : j + 1024]).double())
    L, status = torch.linalg.cholesky_ex(normal)
    fallback = int(status)
    if fallback:
        d = D.double()
        normal = d.T @ d + reg
        rhs = d.T @ Y.double()
        L = torch.linalg.cholesky(normal)
    alpha = torch.cholesky_solve(rhs, L)
    # Refine with exact-design residuals without materializing a second full FP64 design.
    history = []
    for it in range(5):
        correction = reg @ alpha
        for start in range(0, len(x), 4096):
            block = D[start : start + 4096].double()
            correction.addmm_(block.T, block @ alpha - Y[start : start + 4096].double())
        ratio = float(correction.norm() / rhs.norm())
        history.append(ratio)
        if not math.isfinite(ratio):
            raise ArithmeticError("invalid refinement")
        if ratio < 1e-7:
            break
        if it == 4:
            fallback = -1
            d = D.double()
            alpha = torch.cholesky_solve(d.T @ Y.double(), torch.linalg.cholesky(d.T @ d + reg))
            break
        alpha = alpha - torch.cholesky_solve(correction, L)

    def predict(a, t):
        Q = (encode(a) - mu) / scale
        scores = design(Q) @ alpha.float() + offset
        if not scores.isfinite().all():
            raise ArithmeticError("nonfinite scores")
        pred = scores.argmax(1)
        return int((pred == t).sum()), pred

    validation, _ = predict(v, u)
    sync(device)
    fit = time.perf_counter() - t0
    t = time.perf_counter()
    correct, pred = predict(e, z)
    sync(device)
    query = time.perf_counter() - t
    peak = torch.cuda.max_memory_allocated() - base if device == "cuda" else None

    # Independent FP64 products on the actual FP32 design, outside measured fitting and inference.
    dd = D.double()
    delta = reg @ alpha + dd.T @ (dd @ alpha - Y.double())
    error = float(delta.norm() / (dd.T @ Y.double()).norm())
    if not math.isfinite(error):
        raise ArithmeticError("invalid solve")
    return dict(
        mode=name,
        seed=seed,
        feature=round(feature_time, 6),
        fit=round(fit, 6),
        query=round(query, 6),
        correct=correct,
        val=validation,
        peak=peak,
        refinement=history,
        fp64_residual=error,
        fallback=fallback,
        dim=b.size(1),
        centers=0 if linear else len(C),
        coeff=n * 10,
        pred=hashlib.sha256(pred.cpu().numpy().astype("u1").tobytes()).hexdigest(),
    )


def spatial_trial(smoke=False):
    torch.set_num_threads(1)
    device = "cpu" if smoke else "cuda"
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    if smoke:
        g = torch.Generator().manual_seed(353)
        data = [
            t
            for n in (1200, 100, 350)
            for t in (
                torch.randint(256, (n, 28, 28), generator=g),
                torch.randint(10, (n,), generator=g),
            )
        ]
    else:
        data = images()
    parts = [
        torch.as_tensor(a, device=device, dtype=torch.long if i % 2 else torch.float32)
        for i, a in enumerate(data)
    ]
    for i in (0, 2, 4):
        parts[i] = parts[i] / 255.0
    sync(device)
    start = time.perf_counter()
    kernel(parts[0].device, torch.float32)
    demo = FastNet().float().to(device).eval().transport
    demo(descriptor(parts[0][:32]))
    sync(device)
    setup = time.perf_counter() - start
    del demo
    results = []
    for seed in SEEDS_LARGE[: 1 if smoke else 5]:
        idx = torch.randperm(len(parts[0]), generator=torch.Generator().manual_seed(seed + 71))[
            : 128 if smoke else 2048
        ].to(device)
        order = PATCH_ARMS.copy()
        random.Random(seed).shuffle(order)
        for name in order:
            record = one_shot(name, seed, parts, idx)
            print(name, record["val"], record["correct"], flush=True)
            results.append(record)
    return dict(
        key="smoke" if smoke else DATA,
        hardware="cpu" if smoke else torch.cuda.get_device_name(0),
        torch=str(torch.__version__),
        cuda=torch.version.cuda,
        setup=setup,
        results=results,
    )


if __name__ == "__main__":
    with open("local.json", "w") as f:
        json.dump(spatial_trial(), f, separators=(",", ":"), allow_nan=False)
