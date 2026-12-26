"""Cost-aware direct and two-stage baselines on paired counterfactual outcomes.

Each auxiliary split reserves disjoint speaker groups for fitting the expert,
calibrating the recourse rule, and evaluating that rule to label the root.
"""

from dataclasses import dataclass

import numpy as np
from media import evaluate_panel, subset, train_expert

PRICE = np.arange(4) / 64


def net(q):
    if (
        q.ndim != 3
        or q.shape[1:] != (4, 4)
        or not np.isfinite(q).all()
        or q.min() < 0
        or q.max() > 1
    ):
        raise ValueError("invalid score panel")
    return q.sum(2) / 8 + q.min(2) / 2 - PRICE


def transformed(q, eta):
    if eta < 0 or not np.isfinite(eta):
        raise ValueError("invalid preference")
    r = net(q)
    return -np.expm1(-eta * r) / eta if eta else r


def compact(design):
    if design.ndim != 2 or design.shape[1] != 259 or not np.isfinite(design).all():
        raise ValueError("invalid visible design")
    sound = design[:, :64].reshape(-1, 4, 16)
    early, last, motion = np.split(design[:, 64:256], 3, axis=1)

    def stats(t):
        return np.stack((t.mean(1), t.std(1), np.abs(t).mean(1), np.abs(t).max(1)), 1)

    return np.column_stack(
        (
            design[:, 256:],
            sound.mean(2),
            sound.std(2),
            stats(np.diff(sound, axis=1).reshape(-1, 48)),
            stats(early),
            stats(last),
            stats(motion),
        )
    )


def child_features(root, next_obs):
    p0, p1 = root[:, 256], next_obs[:, 256]
    # No action-law feature or outcome is derived from q here.
    return np.column_stack(
        (compact(root), compact(next_obs), np.abs(p0 - p1), (p0 > 0.5) != (p1 > 0.5))
    )


@dataclass(frozen=True)
class Ridge:
    mu: np.ndarray
    sd: np.ndarray
    center: np.ndarray
    coef: np.ndarray

    def __call__(self, x):
        return self.center + np.clip((x - self.mu) / self.sd, -5, 5) @ self.coef


def fit(x, y, penalty):
    if not 0 < penalty or not np.isfinite(penalty):
        raise ValueError("non-positive ridge penalty")
    mean = x.mean(0)
    sd = np.maximum(x.std(0), 0.01)
    z = np.clip((x - mean) / sd, -5, 5)
    # Explicitly re-center the intercept after clipping.
    avg = z.mean(0)
    z = z - avg
    center = y.mean(0)
    coef = np.linalg.solve(
        z.T @ z + len(x) * penalty * np.eye(z.shape[1]), z.T @ (y - center)
    )
    return Ridge(mean, sd, center - avg @ coef, coef)


def children(x, q, eta, penalty):
    score = transformed(q, eta)
    return tuple(
        fit(child_features(x[:, 0], x[:, a]), score[:, 3] - score[:, a], penalty)
        for a in (1, 2)
    )


def labels(x, q, calibrators, eta):
    util = transformed(q, eta)
    offers = [util[:, 0]]
    for a in (1, 2):
        pred = calibrators[a - 1](child_features(x[:, 0], x[:, a]))
        offers.append(np.where(pred > 0, util[:, 3], util[:, a]))
    return np.stack(offers, 1) - util[:, :1]


def recourse_data(data, folds=6):
    people = np.unique(data["actor"])
    if len(people) % folds or folds < 3:
        raise ValueError("independent calibration set required")
    groups = np.split(people, folds)
    pieces = []
    for j, hold in enumerate(groups):
        test = np.isin(data["actor"], hold)
        valid = np.isin(data["actor"], groups[(j + 1) % folds])
        base = subset(data, ~(test | valid))
        experts = [train_expert(base, m) for m in range(4)]
        valid_x, valid_q = evaluate_panel(experts, subset(data, valid))
        root_x, root_q = evaluate_panel(experts, subset(data, test))
        pieces.append((valid_x, valid_q, root_x, root_q))
    return tuple(np.stack([p[k] for p in pieces]) for k in range(4))


@dataclass(frozen=True)
class Rule:
    root: Ridge
    follow: tuple

    def begin(self, visible):
        path = int(self.root(compact(visible))[0].argmax())
        if self.follow:
            return path, visible
        return (1 if path == 3 else path), path

    def resume(self, carry, first, visible):
        if not self.follow:
            return bool(carry == 3)
        return bool(self.follow[first - 1](child_features(carry, visible))[0] > 0)

    def routes(self, x):
        action = self.root(compact(x[:, 0])).argmax(1)
        if not self.follow:
            return action
        route = action.copy()
        for first in (1, 2):
            take = action == first
            if not take.any():
                continue
            gain = self.follow[first - 1](child_features(x[take, 0], x[take, first]))
            route[take] += 2 * (gain > 0)
        return route


def baseline(x, q, panels, eta, penalty, adaptive):
    if not adaptive:
        score = transformed(q, eta)
        return Rule(fit(compact(x[:, 0]), score - score[:, :1], penalty), ())
    evidence = []
    gains = []
    for cx, cq, rx, rq in zip(*panels, strict=True):
        evidence.append(compact(rx[:, 0]))
        gains.append(labels(rx, rq, children(cx, cq, eta, penalty), eta))
    return Rule(
        fit(np.concatenate(evidence), np.concatenate(gains), penalty),
        children(x, q, eta, penalty),
    )
