"""Label-only construction and tuning of compact networks from shared temporal atoms."""

from pathlib import Path
import sys

import torch
from torch import nn

# MODEL
WIDTH = 27
COUNT = 128
RIDGE = 0.005


class Shallow(nn.Module):
    def __init__(self, kind):
        super().__init__()
        self.layer = nn.Linear(98, WIDTH)
        self.head = nn.Linear(WIDTH * 8, 10)
        if kind == "boundary":
            self.node = FastNet(98, True).transport
        elif kind == "tanh":
            self.node = nn.Tanh()
        elif kind == "affine":
            self.node = nn.Identity()
        else:
            raise ValueError(kind)

    def forward(self, x):
        return self.head(self.node(self.layer(x)).transpose(1, 2).flatten(1))


def stationary(X, Y, penalty):
    gram = X.T @ X / len(X)
    gram.diagonal().add_(penalty)
    rhs = X.T @ Y / len(X)
    factor = torch.linalg.cholesky(gram)
    w = torch.cholesky_solve(rhs, factor)
    return w, float((gram @ w - rhs).norm() / rhs.norm())


def proposals(x, y, seed):
    # Only training data, eight local rows of a shared final linear target per class.
    z = x.flatten(1).double()
    z = z - z.mean(0)
    direction, defect = stationary(z, y, 0.02)
    proto = direction.reshape(8, 98, 10).permute(1, 0, 2).reshape(98, 80)
    rng = torch.Generator().manual_seed(41020 + seed)
    other = torch.randn(98, COUNT - 80, generator=rng, dtype=torch.double)
    w = torch.cat((proto, other.to(x.device)), 1)
    scale = torch.std(x.reshape(-1, 98).double() @ w, dim=0, correction=0)
    w = w * (0.85 / scale.clamp_min(1e-8))
    b = 0.35 * torch.randn(COUNT, generator=rng)
    ids = torch.randperm(COUNT, generator=rng).to(x.device)
    return w.float()[:, ids].contiguous(), b.to(x.device)[ids], defect


def forward_selection(X, Y, nunits):
    # The diagonal blocks of the residual Gram and the remaining cross-products
    # are sufficient to score every unchosen eight-frame block in one batch.
    n = X.shape[1] // 8
    R = X.T @ X / len(X)
    R.diagonal().add_(RIDGE)
    B = X.T @ Y / len(X)
    idx = torch.arange(n, device=X.device)
    chosen = torch.zeros(n, dtype=torch.bool, device=X.device)
    eye = torch.eye(8, device=X.device, dtype=X.dtype)
    path = []
    for _ in range(nunits):
        blocks = R.view(n, 8, n, 8).permute(0, 2, 1, 3)[idx, idx]
        blocks = torch.where(chosen[:, None, None], eye, blocks)
        L, info = torch.linalg.cholesky_ex(blocks)
        if int(info.abs().sum()):
            raise ArithmeticError("block factorization")
        scores = torch.linalg.solve_triangular(L, B.view(n, 8, -1), upper=False)
        gains = scores.square().sum((1, 2)).masked_fill(chosen, -1.0)
        j = int(gains.argmax())
        path.append([j, float(gains[j])])
        chosen[j] = True
        T = torch.linalg.solve_triangular(L[j], R[j * 8 : j * 8 + 8], upper=False)
        R.addmm_(T.T, T, alpha=-1)
        B.addmm_(T.T, scores[j], alpha=-1)
    return path


@torch.no_grad()
def program_model(model, x, y, seed, select):
    target = one_hot(y, 10).double()
    mu = target.mean(0)
    Y = target - mu
    w, b, defect = proposals(x, Y, seed)
    if not select:
        w, b = w[:, :WIDTH].contiguous(), b[:WIDTH]
    h = torch.cat(
        [model.node(t @ w + b).transpose(1, 2).flatten(1) for t in x.split(2048)]
    ).double()
    sd, mean = torch.std_mean(h, 0, correction=0)
    sd = sd.clamp_min(1e-3)
    D = (h - mean) / sd
    del h
    path = forward_selection(D, Y, WIDTH) if select else []
    ids = [j for j, _ in path] if path else list(range(WIDTH))
    cols = torch.tensor(ids, device=x.device)
    body = (cols[:, None] * 8 + torch.arange(8, device=x.device)).flatten()
    A = D[:, body]
    coeff, fit_error = stationary(A, Y, RIDGE)
    base = float(Y.square().sum() / len(x))
    objective = float((A @ coeff - Y).square().sum() / len(x) + RIDGE * coeff.square().sum())
    if path:
        if len(set(ids)) != WIDTH or abs(base - objective - sum(v for j, v in path)) > 1e-8:
            raise ArithmeticError("objective mismatch")
    model.layer.weight.copy_(w[:, cols].T)
    model.layer.bias.copy_(b[cols])
    readout = coeff / sd[body, None]
    model.head.weight.copy_(readout.T)
    model.head.bias.copy_(mu - mean[body] @ readout)
    diff = float((model(x[:256]).double() - mu - A[:256] @ coeff).abs().max())
    if diff > 2e-4 or max(defect, fit_error) > 1e-8:
        raise ArithmeticError((diff, defect, fit_error))
    return dict(
        path=path,
        base=base,
        objective=objective,
        defect=defect,
        fit_error=fit_error,
        write_error=diff,
    )


GROW_MODES = [
    "boundary_subset",
    "boundary_select",
    "tanh_select",
    "affine_select",
    "boundary_bp",
    "tanh_bp",
    "boundary_tune",
]


def grow_trial(device, mode, seed, parts, order):
    x, y, v, u, e, z = parts
    kind, algo = mode.split("_")
    torch.manual_seed(seed)
    sync(device)
    base = 0
    if device == "cuda":
        torch.cuda.reset_peak_memory_stats()
        base = torch.cuda.memory_allocated()
    t0 = time.perf_counter()
    model = Shallow(kind).float().to(device)
    count = sum(p.numel() for p in model.parameters())
    history = []
    chosen = {}
    report = None

    def validate(epoch):
        val, _ = evaluate(model.eval(), v, u)
        for threshold in (90, 95, 97):
            if 100 * val >= threshold * len(u) and threshold not in chosen:
                chosen[threshold] = (epoch, [p.detach().clone() for p in model.parameters()])
        sync(device)
        history.append([epoch, val, time.perf_counter() - t0])

    if algo != "bp":
        report = program_model(model.eval(), x, y, seed, algo != "subset")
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
    correct, pred = evaluate(model, e, z)
    sync(device)
    query = time.perf_counter() - t0
    peak = torch.cuda.max_memory_allocated() - base if device == "cuda" else None
    marks = {}
    with torch.no_grad():
        for number, (epoch, weights) in chosen.items():
            for p, b in zip(model.parameters(), weights, strict=True):
                p.copy_(b)
            marks[number] = [epoch, evaluate(model, e, z)[0]]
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


# GENERATOR
def build_grow():
    from smooth_package import build_smooth
    from contract_package import change

    code = build_smooth()
    new = Path(__file__).read_text().split("# MODEL\n", 1)[1].split("# GENERATOR\n", 1)[0]
    code = (
        code[: code.index("class PairedAttention")]
        + code[code.index("def evaluate(fn,") : code.index("def study(device,")]
        + new
        + code[code.index("def experiment(smoke=") :]
    )
    code = change(
        code,
        [
            (
                '        modes = ["quadratic","fast","attention"]',
                "        modes = GROW_MODES.copy()",
            ),
            (
                "r = study(device, name, s, values, order, idx)",
                "r = grow_trial(device, name, s, values, order)",
            ),
            ('with open("smooth.json",', 'with open("grow.json",'),
        ],
    )
    compile(code, "grow.py", "exec")
    return code


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(build_grow())
