"""Batch ridge deletion. Membership and the frozen feature version are caller preconditions."""
from dataclasses import dataclass

import numpy as np
from scipy import sparse
from scipy.linalg import cho_factor, cho_solve


@dataclass(frozen=True)
class State:
    inverse: np.ndarray
    weights: np.ndarray


def moments(x, targets, ridge=0.0):
    """Use the ridge penalty exactly once for the full or surviving design."""
    if not np.isfinite(ridge) or ridge < 0 or x.shape[0] != targets.shape[0]:
        raise ValueError("invalid design or penalty")
    gram = x.T @ x
    if sparse.issparse(gram):
        gram = gram.toarray()
    gram.flat[::gram.shape[0]+1] += ridge
    return gram, x.T @ targets


def solve(gram, rhs):
    fact = cho_factor(gram, lower=True)
    inv = cho_solve(fact, np.eye(len(gram)))
    return State((inv+inv.T)*0.5, cho_solve(fact, rhs))


def qr_rows(u, v):
    """An equivalent dense factor of the source moments, without a privacy guarantee."""
    upper = np.linalg.qr(np.column_stack((u, v)), mode="r")
    return upper[:, :u.shape[1]], upper[:, u.shape[1]:]


def schur(state, u):
    z = state.inverse @ u.T
    s = np.eye(len(u))-u @ z
    return z, (s+s.T)*0.5


def remove(state, u, v):
    """Jointly update every output and the reusable inverse by a single m by m solve."""
    if (u.ndim != 2 or v.ndim != 2 or len(u) != len(v) or not len(u)
            or (u.shape[1], v.shape[1]) != state.weights.shape):
        raise ValueError("invalid source block")
    z, s = schur(state, u)
    gain = cho_solve(cho_factor(s, lower=True), z.T).T
    inv = state.inverse+gain @ z.T
    w = state.weights+gain @ (u @ state.weights-v)
    if not np.isfinite(w).all() or not np.isfinite(inv).all():
        raise ArithmeticError("nonfinite downdate")
    return State((inv+inv.T)*0.5, w)


def extrema(x):
    return dict(min=float(np.min(x)), median=float(np.median(x)), max=float(np.max(x)))


def column_impact(old, new, u, v, positive):
    """The two groups are defined by the source labels prior to any QR rotation."""
    before = u @ old.weights
    signal = u.T @ (before-v)
    shift = np.max(np.abs(new.weights-old.weights), axis=0)
    result = {}
    for group, cols in (("positive", positive), ("other", ~positive)):
        result[group] = dict(columns=int(cols.sum()), changed=int((shift[cols] > 1e-10).sum()),
                             weight_linf=extrema(shift[cols]),
                             on_removed_l2=extrema(np.linalg.norm(before[:, cols], axis=0)),
                             signal_l2=extrema(np.linalg.norm(signal[:, cols], axis=0)))
    return result


def score_report(w, reference, z, labels, positive):
    scores, expected = z @ w, z @ reference.weights
    if not np.isfinite(scores).all() or not np.isfinite(expected).all():
        raise ArithmeticError("nonfinite decision scores")
    predicted, target = scores.argmax(axis=1), expected.argmax(axis=1)
    changed = predicted != target
    correct = predicted == labels
    groups = {}
    for group, mask in (("positive", positive[labels]), ("other", ~positive[labels])):
        groups[group] = dict(rows=int(mask.sum()), correct=int(correct[mask].sum()),
                             different=int(changed[mask].sum()))
    return dict(max_weight_error=float(np.max(np.abs(w-reference.weights))),
                max_score_error=float(np.max(np.abs(scores-expected))),
                different=int(changed.sum()), correct=int(correct.sum()),
                changed_between_other=int((changed & ~positive[predicted] & ~positive[target]).sum()),
                by_truth=groups)


def check(state, reference, gram, rhs, z, labels, positive):
    report = score_report(state.weights, reference, z, labels, positive)
    inv = float(np.linalg.norm(gram @ state.inverse-np.eye(len(gram)), ord=np.inf))
    err = float(np.linalg.norm(gram @ state.weights-rhs)/np.linalg.norm(rhs))
    report.update(inverse_residual=inv, normal_relative=err,
                  max_inverse_error=float(np.max(np.abs(state.inverse-reference.inverse))))
    report["passes"] = (inv < 1e-8 and err < 1e-8 and report["different"] == 0
                        and report["max_weight_error"] < 1e-7 and report["max_score_error"] < 1e-7)
    return report
