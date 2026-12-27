"""Global terminal decision for log score and three squared errors."""
import numpy as np
from scipy.special import logsumexp, softmax
from model import losses, ETA


def entropy_costs(state_prob, table, eta=ETA):
    # table axes: request, head, joint state
    return logsumexp(log_prior(state_prob) + eta * table.mean(1), axis=1) / eta


def log_prior(prob):
    if (prob.ndim != 2 or np.min(prob) < 0 or not np.isfinite(prob).all()
            or np.max(abs(prob.sum(1)-1)) > 1e-10):
        raise ValueError("invalid posterior")
    return np.log(prob, where=prob > 0, out=np.full_like(prob, -np.inf, dtype=float))


def optimize(prob, centers, collective=True, tol=1e-9, limit=150):
    """Tilt by total loss or by each head separately. Return per-example upper gaps."""
    lp = log_prior(prob)
    if any(len(c) != prob.shape[1] for c in centers) or len(centers) != 4:
        raise ValueError("invalid centers")
    actions = [prob @ c for c in centers]
    step = .5
    for i in range(limit):
        current = losses(actions, centers)
        if collective:
            tilted = softmax(lp + ETA * current.mean(1), axis=1)
            weights = [tilted] * 4
        else:
            weights = list(softmax(lp[:, None] + ETA * current / 4, axis=-1).transpose(1, 0, 2))
        target = [w @ c for w, c in zip(weights, centers, strict=True)]
        gain = current - losses(target, centers)
        gap = sum((w*g).sum(-1) for w, g in zip(weights, gain.transpose(1, 0, 2), strict=True))/4
        if not np.isfinite(gap).all() or gap.min() < -1e-10:
            raise ArithmeticError("inconsistent stopping gap")
        if gap.max() <= tol:
            return actions, gap, i + 1
        if i in (49, 99):
            step *= .5
        actions = [a + step*(b-a) for a, b in zip(actions, target, strict=True)]
    raise ArithmeticError(f"residual {gap.max()} after {limit} iterations")


def coherent(prob, centers, candidate):
    """Maximal movement on a segment within all MAP decision cells (to 24 bisections)."""
    code = prob.argmax(1)
    base = [c[code] for c in centers]
    lo = np.zeros(len(prob))
    hi = np.ones(len(prob))

    def mix(t):
        return [a + t[:, None]*(b-a) for a, b in zip(base, candidate, strict=True)]

    def accepted(t):
        return (losses(mix(t), centers).argmin(-1) == code[:, None]).all(-1)

    if not accepted(lo).all():
        raise ValueError("ambiguous code")
    lo[accepted(hi)] = 1
    for _ in range(24):
        mid = .5*(lo+hi)
        valid = accepted(mid)
        lo = np.where(valid, mid, lo)
        hi = np.where(valid, hi, mid)
    return mix(lo), lo


def decisions(prob, centers):
    joint, gap, steps = optimize(prob, centers)
    separate, marginal_gap, count = optimize(prob, centers, False)
    kept, movement = coherent(prob, centers, joint)
    codes = np.exp(ETA * losses(centers, centers).mean(1))
    best = (prob @ codes.T).argmin(-1)
    choices = {"map": [c[prob.argmax(-1)] for c in centers],
               "mean": [prob @ c for c in centers],
               "hard": [c[best] for c in centers],
               "independent": separate, "joint": joint, "coherent": kept}
    report = dict(gap=float(gap.max()), iterations=steps,
                  independent_gap=float(marginal_gap.max()), independent_iterations=count,
                  clipped=int((movement < 1).sum()), mean_movement=float(movement.mean()))
    return choices, report
