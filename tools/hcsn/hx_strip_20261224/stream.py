"""Five sequential speaker additions, exact standardized ridge from moments."""

import json
import time
from math import prod

import torch
from torch.nn.functional import one_hot

from adapt import features
from datasets import speech
from model import Encoder
from write import direct, solve


def append(stats, h, targets):
    return stats[0] + h.T @ h, stats[1] + h.T @ targets


def fit(stats):
    # H includes a final constant coordinate. Center every nonconstant column.
    gram, cross = stats
    n = gram[-1, -1]
    mean = gram[:-1, -1] / n
    mean_y = cross[-1] / n
    covariance = gram[:-1, :-1] / n - torch.outer(mean, mean)
    rhs = cross[:-1] / n - torch.outer(mean, mean_y)
    variance = covariance.diag().clamp_min(1e-8)
    a = covariance + 0.02 * variance.diag()
    w = torch.linalg.solve(a, rhs)
    return torch.cat([w, (mean_y - mean @ w)[None]], 0)


def reference(h, labels):
    z = h[:, :-1]
    scale = z.std(0, correction=0).clamp_min(1e-4)
    w, b = solve(z / scale, labels, 0.02)
    return torch.cat([w / scale[:, None], b[None]], 0)


def evaluate(h, w, labels):
    score = h @ w
    if not torch.isfinite(score).all():
        raise ArithmeticError("prediction")
    return (score.argmax(1) == labels).reshape(-1, 50).sum(1).tolist()


@torch.no_grad()
def session(data, fold, seed):
    torch.manual_seed(seed)
    raw, y, speaker, index, _ = data
    names = sorted(set(speaker))
    order = names[fold:] + names[:fold]
    fit_set = [
        (speaker == s) & (index >= 5) & (index < (50 if i == 0 else 25))
        for i, s in enumerate(order)
    ]
    evaluation = [(speaker == s) & (index < 5) for s in order]
    if [int(m.sum()) for m in fit_set] != [450, 200, 200, 200, 200, 200] or any(
        m.sum() != 50 for m in evaluation
    ):
        raise ArithmeticError("incomplete speaker")
    old = raw[fit_set[0]]
    x = torch.tensor((raw - old.mean((0, 1))) / old.std((0, 1)).clip(0.0001), dtype=torch.float32)
    y = torch.tensor(y, dtype=torch.long)
    base = Encoder(x.shape[-1]).float()
    direct(base, x[fit_set[0]], y[fit_set[0]], True)
    # Predictions are read for audit only. No evaluation states enter an edit.
    eval_h = torch.cat([features(base, x[m]) for m in evaluation])
    truth = torch.cat([y[m] for m in evaluation])
    d = eval_h.shape[1]
    zero = (torch.zeros(d, d, dtype=torch.float64), torch.zeros(d, 10, dtype=torch.float64))
    result = dict(
        fold=fold, seed=seed, bytes=sum(prod(a.shape) * a.element_size() for a in zero), stages=[]
    )
    stats = zero
    for stage, mask in enumerate(fit_set):
        start = time.process_time()
        h = features(base, x[mask])
        labels = one_hot(y[mask], 10).double()
        stats = append(stats, h, labels)
        updated = fit(stats)
        elapsed = time.process_time() - start
        # A separate batch oracle uses all old examples. Its cost includes re-encoding.
        start = time.process_time()
        all_h = torch.cat([features(base, x[m]) for m in fit_set[: stage + 1]])
        all_labels = one_hot(torch.cat([y[m] for m in fit_set[: stage + 1]]), 10).double()
        cached = time.process_time()
        joint = reference(all_h, all_labels)
        end = time.process_time()
        if stage == 0:
            frozen = updated
            local = updated
        else:
            a = h.T @ h / len(h) + 0.02 * torch.eye(d, dtype=h.dtype)
            local = local + torch.linalg.solve(a, h.T @ (labels - h @ local) / len(h))
        arms = dict(
            cumulative=updated,
            joint=joint,
            initial=frozen,
            latest=reference(h, labels),
            residual=local,
        )
        scores = {name: evaluate(eval_h, w, truth) for name, w in arms.items()}
        err = float((eval_h @ (updated - joint)).abs().max())
        if err > 1e-8 or scores["cumulative"] != scores["joint"]:
            raise ArithmeticError("joint replay differs")
        result["stages"].append(
            dict(
                scores=scores,
                max_logit=err,
                update_cpu=elapsed,
                raw_cpu=end - start,
                cached_solve_cpu=end - cached,
            )
        )
    return result


if __name__ == "__main__":
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    data = speech()
    rows = [session(data, fold, seed) for seed in [11, 37, 83, 127, 211] for fold in range(6)]
    print(json.dumps(dict(source=data[-1], rows=rows), allow_nan=False))
