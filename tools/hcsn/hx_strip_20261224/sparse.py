"""Exact nonempty-context compression. All optimizers share the fitted initializer."""

import json
import time

import numpy as np
import torch

from factor import design
from language import text
from matched import novel


def solve(args, mode, steps):
    p0, c0, w0, b, counts, n, prior = args
    p, c, w, bias, weight = [torch.tensor(v) for v in (p0, c0, w0, b, n)]
    i, j = torch.where(weight > 0)
    size = weight[i, j][:, None]
    teacher = 0.98 * torch.tensor(counts, dtype=p.dtype)[i, j] + 0.02 * size * torch.tensor(prior)[j]
    eye = 2 * torch.eye(c.shape[1], dtype=p.dtype)

    def logits(u):
        a, d, f = u
        return (a.index_select(0, i) * d.index_select(0, j)) @ f.T + bias

    def objective(u):
        return -(teacher * logits(u).log_softmax(-1)).sum() + 0.5 * sum(v.square().sum() for v in u)

    def block(ids, other_ids, weights, other, basis, target):
        outer = other[:, :, None] * other[:, None, :]
        gram = (weights @ outer.flatten(1)).view(len(weights), *eye.shape) * (basis.T @ basis)
        rhs = other.index_select(0, other_ids) * (target @ basis)
        acc = rhs.new_zeros(len(weights), len(basis.T)).index_add_(0, ids, rhs)
        return torch.linalg.solve(gram + eye, acc.unsqueeze(-1)).squeeze(-1)

    def sweep(u):
        a, d, f = u
        score = logits(u)
        pseudo = size * (score - bias) + 2 * (teacher - size * score.softmax(-1))
        a = block(i, j, weight, d, f, pseudo)
        d = block(j, i, weight.T, a, f, pseudo)
        keys = a.index_select(0, i) * d.index_select(0, j)
        f = torch.linalg.solve(keys.T @ (size * keys) + eye, keys.T @ pseudo).T
        return a, d, f

    u = p, c, w
    rejected = 0
    if mode == "adam":
        opt = torch.optim.Adam([v.requires_grad_() for v in u], lr=0.05)
        for _ in range(steps):
            opt.zero_grad(set_to_none=True)
            objective(u).backward()
            opt.step()
        u = tuple(v.detach() for v in u)
    else:
        prev = u
        obj = objective(u)
        age = 0
        for _ in range(steps):
            m = age / (age + 3) if mode == "momentum" else 0.0
            z = tuple(x + m * (x - y) for x, y in zip(u, prev)) if m else u
            v = sweep(z)
            val = objective(v)
            if val > obj and m:
                v = sweep(u)
                val = objective(v)
                age = 0
                rejected += 1
            if not val <= obj + 1e-7:
                raise ArithmeticError("likelihood update increased objective")
            prev, u, obj = u, v, val
            age += 1
    return u, bias, float(objective(u)), rejected, len(i)


def metrics(learned, bias, batch):
    p, c, w = learned
    j = batch[:, :-1]
    i = torch.nn.functional.pad(j[:, :-1], (1, 0), value=len(c))
    # Table computed after training, used only to measure the factor model.
    lp = ((p[:, None, :] * c) @ w.T + bias).log_softmax(-1)
    return float(-lp[i, j, batch[:, 1:]].mean() / np.log(2))


def compare(loader, name):
    from pathlib import Path

    reference = json.loads(Path(__file__).with_name(name + ".json").read_text())
    (train, valid, test), k = loader()
    params = []

    def capture(*args):
        params.extend(args)
        return *args[:3], []

    start = time.process_time()
    design(train.numpy(), k, optimizer=capture)
    init = time.process_time() - start
    modes = ["mm", "momentum", "adam"]
    results = {}
    for m in modes:
        solve(params, m, 2)
    for j in range(3):
        for m in modes[j:] + modes[:j]:
            tic = time.process_time()
            u, b, obj, rejected, active = solve(params, m, 128)
            cost = time.process_time() - tic
            if m not in results:
                results[m] = dict(
                    train_cpu=[],
                    objective=obj,
                    restarts=rejected,
                    valid=metrics(u, b, valid),
                    test=metrics(u, b, test),
                )
            if abs(results[m]["objective"] - obj) > 1e-6:
                raise ArithmeticError("non-repeatable solver")
            results[m]["train_cpu"].append(cost)
    for mode in ["mm", "adam"]:
        if (
            abs(results[mode]["test"] - reference[mode + "128"]["test_bpc"]) > 1e-9
            or abs(results[mode]["objective"] - reference[mode + "128"]["last"]) > 1e-5
        ):
            raise ArithmeticError("compressed replay differs")
    return dict(warm_start_cpu=init, active=active, possible=(k + 1) * k, modes=results)


if __name__ == "__main__":
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    out = {name: compare(data, name) for name, data in [("tiny", text), ("novel", novel)]}
    print(json.dumps(out, indent=2, allow_nan=False))
