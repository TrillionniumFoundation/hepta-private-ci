"""Exact blockwise append and rollback for a frozen HCSN kernel readout."""

import json
from statistics import median
from time import process_time

import torch
from torch.nn.functional import one_hot

from dictionary import encode, rbf
from holdout import arrays, metrics
from review import rows, SEEDS


def append(L, weights, D, G, y):
    u = torch.linalg.solve_triangular(L, D, upper=False)
    v = torch.linalg.solve_triangular(L.T, u, upper=True)
    S = G - u.T @ u
    H = torch.linalg.cholesky((S + S.T) * 0.5)
    gain = torch.cholesky_solve(y - D.T @ weights, H)
    out = torch.cat((weights - v @ gain, gain))
    block = torch.cat((torch.cat((L, torch.zeros_like(D)), 1), torch.cat((u.T, H), 1)))
    return block, out


def undo(block, weights, old):
    L = block[:old, :old]
    u = block[old:, :old].T
    v = torch.linalg.solve_triangular(L.T, u, upper=True)
    return L, weights[:old] + v @ weights[old:]


@torch.no_grad()
def experiment(r, mode):
    train, added, query = encode(r, mode)
    # The validation group becomes support exclusively for this post-panel edit experiment.
    # There was no hyperparameter search for the fixed kernel.
    n = len(train)
    if n != 1008 or len(added) != 144 or not (r["valid"].view(8, 3, 6) == torch.arange(6)).all():
        raise ValueError("expected eight support groups")
    Y = one_hot(torch.cat((r["y"], r["valid"])), 6).double() - 1 / 6
    X = torch.cat((train, added))
    gram = rbf(X, X) + 0.1 * torch.eye(len(X), dtype=X.dtype)
    Q = rbf(query, X)
    L0 = torch.linalg.cholesky(gram[:n, :n])
    initial = torch.cholesky_solve(Y[:n], L0)
    start = Q[:, :n] @ initial
    ref = metrics(start.argmax(1), r)
    target = next(v for v in rows("holdout") if v.get("mode") == mode)["fixed"]
    if target["pred"] != ref["pred"]:
        raise ValueError("original classifier changed")
    exact = torch.cholesky_solve(Y, torch.linalg.cholesky(gram))
    final = Q @ exact
    records = []
    for seed in SEEDS:
        order = torch.randperm(8, generator=torch.Generator().manual_seed(seed))
        indices = torch.arange(n)
        weight, L = initial, L0
        path = []
        snapshots = []
        for actor in order:
            size = len(indices)
            new = torch.arange(18) + int(actor) * 18 + n
            both = torch.cat((indices, new))
            D = gram[indices[:, None], new]
            G = gram[new[:, None], new]
            y = Y[new]
            full = gram[both[:, None], both]
            rhs = Y[both]
            t = process_time()
            out, updated = append(L, weight, D, G, y)
            inc = process_time() - t
            t = process_time()
            replay = torch.cholesky_solve(rhs, torch.linalg.cholesky(full))
            batch = process_time() - t
            score = Q[:, both] @ updated
            err = float((score - Q[:, both] @ replay).abs().max())
            fact = float((out @ out.T - full).abs().max())
            if max(err, fact) > 1e-9:
                raise ArithmeticError("append mismatch")
            got = metrics(score.argmax(1), r)
            path.append(
                dict(
                    size=len(both),
                    inc=inc,
                    batch=batch,
                    score_error=err,
                    factor_error=fact,
                    test=got["test"]["correct"],
                    transfer=got["transfer"]["correct"],
                    pred=got["pred"],
                )
            )
            snapshots.append((size, weight))
            L, weight, indices = out, updated, both
        difference = float(abs(score - final).max())
        if difference > 1e-9:
            raise ArithmeticError("permutation dependence")
        back = 0.0
        for k, old in reversed(snapshots):
            L, weight = undo(L, weight, k)
            back = max(back, float((weight - old).abs().max()))
        reset = float((Q[:, :n] @ weight - start).abs().max())
        if max(reset, back) > 1e-9:
            raise ArithmeticError("undo mismatch")
        records.append(
            dict(seed=seed, path=path, order_error=difference, rollback=back, restore_score=reset)
        )
    runs = [entry for part in records for entry in part["path"]]
    return dict(
        mode=mode,
        original=ref,
        final=metrics(final.argmax(1), r),
        max_delta=float(abs(final - start).max()),
        changed=int((start.argmax(1) != final.argmax(1)).sum()),
        paths=records,
        cpu_update=median(s["inc"] for s in runs),
        cpu_batch=median(s["batch"] for s in runs),
    )


if __name__ == "__main__":
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    panel = arrays()
    print(json.dumps([experiment(panel, m) for m in ("white_dual", "raw")], allow_nan=False))
