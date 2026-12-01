"""Attainability controls for direct edits on equity and monetary bond loss."""
import json
from math import exp, pi, sqrt

import numpy as np
from scipy.optimize import brentq, minimize_scalar

from he_xiong_reference import RolloverCell


def run():
    c = RolloverCell()
    risk_free = c.amortized + c.terminal
    recovery = c.recovery_value

    def pair(x):
        return np.array([c.equity(x) / c.boundary, (risk_free - c.bond(x)) / c.face])

    def unscale_loss(loss):
        return brentq(lambda x: pair(x)[1] - loss, 0.0, 3.0, xtol=1e-13)

    # Smooth financial targets are generated from known positive margins to
    # test representability. The updater only receives keys and target pairs.
    keys = np.array([[1.0, 0.1], [0.3, 1.0], [0.9, -0.1], [0.2, 1.0], [0.7, -0.6]])
    protect = np.array([[1.0, 0.2], [-0.2, 1.0], [0.1, 0.2], [0.3, -0.4], [0.1, -0.1]])
    weight = np.array([0.04, -0.05, 0.08, 0.03, -0.02])
    bias = 0.32
    targets = np.column_stack([pair(0.18), pair(0.61)])
    inferred = np.array([unscale_loss(loss) for loss in targets[1]])
    current = bias + weight @ keys
    P = np.eye(keys.shape[0]) - protect @ np.linalg.pinv(protect)
    restricted = P @ keys
    residual = inferred - current
    delta = residual @ np.linalg.pinv(restricted) @ P
    observed = np.column_stack([pair(x) for x in bias + (weight + delta) @ keys])
    old_protected = np.column_stack([pair(x) for x in bias + weight @ protect])
    new_protected = np.column_stack([pair(x) for x in bias + (weight + delta) @ protect])
    good = dict(inferred_margins=inferred.tolist(), starting_margins=current.tolist(),
                projected_key_singular_values=np.linalg.svd(restricted, compute_uv=False).tolist(),
                target_pair_max_abs_error=float(np.max(abs(observed - targets))),
                protected_pair_max_abs_change=float(np.max(abs(new_protected - old_protected))),
                update_norm=float(np.linalg.norm(delta)))

    # A universal inverse Lipschitz constant over this specified margin
    # interval follows from the nonnegative-weight F_tau representation of L
    # and the first normal density term in -F'_m for the positive Table I drift.
    end = 0.65
    t = c.params.maturity
    width = c.params.volatility * sqrt(t)
    z = (end + c.drift * t) / width
    beta = ((c.face - recovery) * exp(-c.q * t) / c.face
            * 2 * exp(-z*z/2) / (width * sqrt(2*pi)))

    # A conflicting pair asks for more equity while keeping the same loss.
    x_loss = 0.30
    before = pair(x_loss)
    impossible = before + np.array([0.12, 0.0])
    x_equity = brentq(lambda x: pair(x)[0] - impossible[0], x_loss, 2.0)
    balance = brentq(lambda x: (impossible[0] - pair(x)[0]) - (impossible[1] - pair(x)[1]),
                     x_loss, x_equity)
    min_linf = float(np.max(abs(pair(balance) - impossible)))
    least_squares = minimize_scalar(lambda x: np.linalg.norm(pair(x) - impossible),
                                    bounds=(x_loss, x_equity), method="bounded",
                                    options=dict(xatol=1e-13))
    conflict = dict(original_margin=x_loss, original_pair=before.tolist(),
                    requested_pair=impossible.tolist(), loss_preserving_equity_error=0.12,
                    equity_only_margin=x_equity, minimax_margin=balance, exact_minimax_error=min_linf,
                    numerical_l2_minimum=float(least_squares.fun), l2_minimizer=float(least_squares.x))

    # The projected edit keys coincide. Preserving K means every permissible
    # delta must then induce identical log-margin changes on the two examples.
    conflicting_keys = np.column_stack([keys[:, 0], keys[:, 0] + 2 * protect[:, 0]])
    differences = np.array([0.18, -0.08])
    conflicting_margins = bias + weight @ conflicting_keys + differences
    attainable_individually = np.array([unscale_loss(pair(x)[1]) for x in conflicting_margins])
    wanted = attainable_individually - (bias + weight @ conflicting_keys)
    projected_conflicting = P @ conflicting_keys
    adjustable = wanted @ np.linalg.pinv(projected_conflicting) @ P
    constraint_error = np.linalg.norm(wanted - adjustable @ conflicting_keys)
    rank_failure = dict(desired_margin_changes=differences.tolist(), projected_key_rank=int(
                        np.linalg.matrix_rank(projected_conflicting, tol=1e-12)),
                        achievable_changes=(adjustable @ conflicting_keys).tolist(),
                        minimal_l2_margin_residual=float(constraint_error),
                        predicted_residual=abs(differences[0] - differences[1]) / sqrt(2))
    if max(good["target_pair_max_abs_error"], good["protected_pair_max_abs_change"]) > 1e-11:
        raise AssertionError("Representable protected edit failed.")
    if not (min_linf > 1e-3 and abs(constraint_error - rank_failure["predicted_residual"]) < 1e-12):
        raise AssertionError("Inconsistent targets or restricted-key conflict escaped the checks.")
    return dict(units=["E/B", "(default_free_bond_same_q-minus-d)/p"],
                recovery=recovery, face=c.face, coupon_over_discount=c.amortized,
                inverse_loss_margin_interval=[0.1, end], analytic_abs_slope_lower_bound=beta,
                inverse_lipschitz_upper_bound=1/beta, feasible=good,
                inconsistent_financial_pair=conflict, inconsistent_protected_keys=rank_failure)


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, allow_nan=False))
