"""Shared temporal subspace writing without autograd. Package with the fixed spline operator."""

from pathlib import Path
import sys

import torch
from torch import nn

# SHARED SPAN
SPAN_ARMS = [
    "local_boundary_write",
    "local_tanh_write",
    "local_affine_write",
    "local_boundary_wide",
    "local_boundary_random",
    "local_boundary_bp",
    "local_tanh_bp",
    "local_boundary_tune",
    "pixels_boundary_write",
    "pixels_boundary_bp",
]


class Compact(nn.Module):
    def __init__(self, kind, features, n):
        super().__init__()
        self.layer = nn.Linear(features, n)
        self.head = nn.Linear(n * 8, 10)
        if kind == "boundary":
            self.node = FastNet(features, True).transport
        elif kind == "tanh":
            self.node = nn.Tanh()
        elif kind == "affine":
            self.node = nn.Identity()
        else:
            raise ValueError(kind)

    def encode(self, x):
        return self.node(self.layer(x)).flatten(1)

    def forward(self, x):
        return self.head(self.encode(x))


def ridge_features(A, Y, level):
    gram = (A.T @ A).double() / len(A)
    gram = (gram + gram.T) * 0.5
    gram.diagonal().add_(level)
    rhs = (A.T @ Y).double() / len(A)
    factor = torch.linalg.cholesky(gram)
    coeff = torch.cholesky_solve(rhs, factor)
    residual = (gram @ coeff - rhs).norm() / rhs.norm()
    return coeff, float(residual)


@torch.no_grad()
def shared_span(model, x, y, seed, algo):
    # SVD via the smaller, symmetric pooled-covariance problem.
    n, steps, d = x.shape
    width = model.layer.out_features
    h = x.reshape(-1, d)
    Y = one_hot(y, 10).float()
    mu = Y.mean(0)
    Y = Y - mu
    V = (h.T @ h).double() / len(h)
    V = (V + V.T) * 0.5
    V.diagonal().add_(0.005)
    C = (x.flatten(1).T @ Y).double().view(steps, d, 10).transpose(0, 1).reshape(d, -1) / n
    L = torch.linalg.cholesky(V)
    U = torch.linalg.solve_triangular(L, C, upper=False)
    # Small eigensolves on CPU. Fixed phase removes sign ambiguity between runs.
    values, axes = torch.linalg.eigh((U @ U.T).cpu())
    axes = axes.flip(1)
    rng = torch.Generator().manual_seed(seed + 917)
    if algo == "random":
        Q = torch.linalg.qr(
            torch.randn(d, width, dtype=torch.double, generator=rng), mode="reduced"
        ).Q
    else:
        Q = axes[:, :width]
    Q = Q * torch.sign(Q[Q.abs().argmax(0), torch.arange(width)])
    rotation = torch.linalg.qr(torch.randn(width, width, dtype=torch.double, generator=rng)).Q
    Q = (Q @ rotation).to(x.device)
    W = torch.linalg.solve_triangular(L.T, Q, upper=True)
    check = float((W.T @ V @ W - torch.eye(width, device=x.device)).abs().max())
    optimum = float(values[-width:].sum() / values.sum())
    fraction = float((Q.T @ U).square().sum() / U.square().sum())
    if check > 1e-8 or (algo != "random" and abs(fraction - optimum) > 1e-9):
        raise ArithmeticError("subspace")
    gain = 0.85 if algo == "wide" else 0.20
    model.layer.weight.copy_(W.T * gain)
    model.layer.bias.zero_()
    Z = torch.cat([model.encode(q) for q in x.split(2048)])
    scale, center = torch.std_mean(Z, 0, correction=0)
    scale = scale.clamp_min(1e-3)
    A = (Z - center) / scale
    coeff, defect = ridge_features(A, Y, 0.005)
    output = coeff / scale.double()[:, None]
    model.head.weight.copy_(output.T)
    model.head.bias.copy_(mu.double() - center.double() @ output)
    actual = model(x[:256])
    error = float((actual.double() - mu.double() - A[:256].double() @ coeff).abs().max())
    # Also bound the residual w.r.t. the original FP32 design, using FP64 products.
    dx = A.double()
    dy = Y.double()
    true_error = float(
        (dx.T @ (dx @ coeff - dy) + len(dx) * 0.005 * coeff).norm() / (dx.T @ dy).norm()
    )
    if defect > 1e-9 or true_error > 1e-3 or error > 3e-4:
        raise ArithmeticError((defect, true_error, error))
    return dict(
        fraction=fraction,
        optimum=optimum,
        orthogonal=check,
        fit=defect,
        design=true_error,
        write=error,
    )


def span_trial(device, mode, seed, parts, order):
    raw, y, v, u, e, z = parts
    source, kind, algo = mode.split("_")
    torch.manual_seed(seed)
    sync(device)
    base = 0
    if device == "cuda":
        torch.cuda.reset_peak_memory_stats()
        base = torch.cuda.memory_allocated()
    t0 = time.perf_counter()

    def extract(q):
        if source == "pixels":
            return q
        return torch.cat([descriptor(t) for t in q.split(2048)])

    width = 27 if source == "pixels" else 34
    x = extract(raw)
    center = x.mean(0)
    sd = x.std((0, 1), correction=0).clamp_min(0.03)
    x = (x - center) / sd

    def prepare(q):
        return (extract(q) - center) / sd

    v = prepare(v)
    model = Compact(kind, x.shape[-1], width).float().to(device)
    count = sum(p.numel() for p in model.parameters())
    history = []
    chosen = {}
    report = None

    def validate(epoch):
        val, _ = evaluate(model.eval(), v, u)
        for threshold in (90, 95, 97, 98):
            if 100 * val >= threshold * len(u) and threshold not in chosen:
                chosen[threshold] = (epoch, [p.detach().clone() for p in model.parameters()])
        sync(device)
        history.append([epoch, val, time.perf_counter() - t0])

    if algo != "bp":
        report = shared_span(model.eval(), x, y, seed, algo)
        validate(0)
    if algo in ("bp", "tune"):
        if algo == "tune":
            with torch.no_grad():
                for p in model.head.parameters():
                    p.mul_(8)
        opt = torch.optim.AdamW(model.parameters(), lr=0.004, weight_decay=0.01)
        for epoch, groups in enumerate(order, 1):
            model.train()
            for j in groups:
                opt.zero_grad(set_to_none=True)
                loss = cross_entropy(model(x[j]), y[j])
                loss.backward()
                opt.step()
            validate(epoch)
    sync(device)
    t0 = time.perf_counter()
    test = prepare(e)
    correct, pred = evaluate(model, test, z)
    sync(device)
    query = time.perf_counter() - t0
    peak = torch.cuda.max_memory_allocated() - base if device == "cuda" else None
    marks = {}
    with torch.no_grad():
        for number, (epoch, weights) in chosen.items():
            for p, b in zip(model.parameters(), weights, strict=True):
                p.copy_(b)
            marks[number] = [epoch, evaluate(model, test, z)[0]]
    return dict(
        mode=mode,
        seed=seed,
        device=pred.device.type,
        parameters=count,
        program=report,
        query=query,
        peak=peak,
        history=history,
        correct=correct,
        marks=marks,
        pred=hashlib.sha256(pred.cpu().numpy().astype("u1").tobytes()).hexdigest(),
    )


# COMPOSE SPAN
def build_span():
    from smooth_package import build_smooth
    from contract_package import change

    code = build_smooth()
    patch = Path(__file__).with_name("patch_trial.py").read_text()
    descriptor = patch[patch.index("def descriptor(") : patch.index("@torch.no_grad()")]
    new = Path(__file__).read_text().split("# SHARED SPAN\n", 1)[1].split("# COMPOSE SPAN\n", 1)[0]
    code = (
        code[: code.index("class PairedAttention")]
        + code[code.index("def evaluate(fn,") : code.index("def study(device,")]
        + patch.split("# LOCAL")[0]
        + descriptor
        + new
        + code[code.index("def experiment(smoke=") :]
    )
    code = change(
        code,
        [
            (
                '        modes = ["quadratic","fast","attention"]',
                "        modes = SPAN_ARMS.copy()",
            ),
            (
                "r = study(device, name, s, values, order, idx)",
                "r = span_trial(device, name, s, values, order)",
            ),
            ('with open("smooth.json",', 'with open("span.json",'),
        ],
    )
    compile(code, "span.py", "exec")
    return code


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(build_span())
