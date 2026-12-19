#!/usr/bin/env python3
"""Finite risk-sensitive log-score optima, not a learned-belief calibration tool.

The data law is fixed and known; score(q,h)=log(q[h]). Entropic preferences
over this score generally optimize a different distribution from that law.
All calculations are float64 references, not outward-rounded certificates.
"""
import math


def probability(values):
    p = tuple(float(x) for x in values)
    if not p or len(p) > 4096 or any(not math.isfinite(x) or x <= 0 for x in p):
        raise ValueError("a finite strictly positive probability vector is required")
    total = math.fsum(p)
    if abs(total - 1.) > 2e-12:
        raise ValueError("probability mass differs from one")
    return tuple(x / total for x in p)


def risk(value):
    value = float(value)
    if not math.isfinite(value) or not 0 <= value <= 1e6:
        raise ValueError("eta must be in the declared finite numeric profile [0, 1e6]")
    return value


def ce(values, weights, eta):
    p, eta = probability(weights), risk(eta)
    x = tuple(float(v) for v in values)
    if len(p) != len(x) or any(not math.isfinite(v) for v in x):
        raise ValueError("finite values must match the probability geometry")
    mean = math.fsum(w * v for w, v in zip(p, x))
    if eta == 0:
        return mean
    span = max(x) - min(x)
    if not math.isfinite(eta * span):
        raise ValueError("scaled range exceeds the numeric profile")
    if eta * span < .5:
        delta = math.fsum(w * math.expm1(-eta * (v - mean)) for w, v in zip(p, x))
        return mean - math.log1p(delta) / eta
    anchor = min(x)
    return anchor - math.log(math.fsum(w * math.exp(-eta * (v - anchor)) for w, v in zip(p, x))) / eta


def log_score(p, q, eta):
    p, q = probability(p), probability(q)
    if len(p) != len(q):
        raise ValueError("data and predictive laws have different support")
    return ce(tuple(math.log(v) for v in q), p, eta)


def properized_log_score(p, q, eta):
    """Explicitly change the reward so common-eta CE elicits the true law.

    This cancels risk distortion of this calibration score. It is not the
    original risk-sensitive log-score objective, and is not valid for an
    arbitrary varying-eta recursion without another derivation.
    """
    p, q, eta = probability(p), probability(q), risk(eta)
    if len(p) != len(q):
        raise ValueError("data and predictive laws have different support")
    logs = tuple(math.log(v) for v in q)
    rewards = logs if eta == 0 else tuple(-math.log1p(-eta * v) / eta for v in logs)
    return ce(rewards, p, eta)


def normalize_log_weights(log_weights):
    anchor = max(log_weights)
    weights = tuple(math.exp(x - anchor) for x in log_weights)
    if any(x == 0 or not math.isfinite(x) for x in weights):
        raise ValueError("positive optimal mass underflows the numeric profile")
    total = math.fsum(weights)
    return tuple(x / total for x in weights)


def optimum(p, eta):
    """Unique full-simplex optimum for positive p; no neural class restriction."""
    p, eta = probability(p), risk(eta)
    alpha = 1. / (1. + eta)
    q = normalize_log_weights(tuple(alpha * math.log(x) for x in p))
    truth_score, optimal_score = log_score(p, p, eta), log_score(p, q, eta)
    kl = math.fsum(x * (math.log(x) - math.log(y)) for x, y in zip(p, q))
    # The moment minimization's KKT condition is constant p_i q_i^(-eta-1).
    log_kkt = tuple(math.log(x) - (1 + eta) * math.log(y) for x, y in zip(p, q))
    return dict(p=p, eta=eta, alpha=alpha, q=q,
                true_law_risk_score=truth_score, optimal_risk_score=optimal_score,
                risk_score_improvement=optimal_score - truth_score,
                expected_log_score_regret=kl,
                total_variation=.5 * math.fsum(abs(x - y) for x, y in zip(p, q)),
                log_kkt_spread=max(log_kkt) - min(log_kkt),
                calibrated_distribution_claim=False)


def inverse_optimal_law(q, eta):
    """Only inverts the exact unrestricted optimum; not a calibration guarantee."""
    q, eta = probability(q), risk(eta)
    logs = tuple((1. + eta) * math.log(x) for x in q)
    if any(not math.isfinite(x) for x in logs):
        raise ValueError("scaled predictive log-mass exceeds numeric profile")
    return normalize_log_weights(logs)


def _joint(rows):
    rows = tuple(tuple(float(x) for x in row) for row in rows)
    if not rows or not rows[0] or len({len(row) for row in rows}) != 1:
        raise ValueError("joint law must be a nonempty rectangular table")
    flat = probability(x for row in rows for x in row)
    width = len(rows[0])
    joint = tuple(tuple(flat[i * width + j] for j in range(width)) for i in range(len(rows)))
    mass = tuple(math.fsum(row) for row in joint)
    conditional = tuple(tuple(x / m for x in row) for row, m in zip(joint, mass))
    return joint, mass, conditional


def hierarchical_score(p_joint, q_joint, eta_outer, eta_inner):
    """Same joint forecast, with the true row revealed before terminal scoring."""
    p, pm, pc = _joint(p_joint)
    q, _, _ = _joint(q_joint)
    if len(p) != len(q) or len(p[0]) != len(q[0]):
        raise ValueError("joint support mismatch")
    inner = tuple(ce(tuple(math.log(x) for x in row), weights, eta_inner)
                  for row, weights in zip(q, pc))
    return ce(inner, pm, eta_outer)


def hierarchical_optimum(p_joint, eta_outer, eta_inner):
    """Two-stage finite optimum; changing eta can also change marginal weights."""
    p, pm, pc = _joint(p_joint)
    es, et = risk(eta_outer), risk(eta_inner)
    inner = tuple(optimum(row, et) for row in pc)
    inner_best = tuple(row["optimal_risk_score"] for row in inner)
    # q_i is proportional to [p_i exp(-eta_outer * inner_best_i)]^(1/(1+eta_outer)).
    logs = tuple((math.log(m) - es * v) / (1 + es) for m, v in zip(pm, inner_best))
    if any(not math.isfinite(x) for x in logs):
        raise ValueError("hierarchical optimum exceeds numeric profile")
    qm = normalize_log_weights(logs)
    qc = tuple(row["q"] for row in inner)
    q = tuple(tuple(m * x for x in row) for m, row in zip(qm, qc))
    value = hierarchical_score(p, q, es, et)
    truth = hierarchical_score(p, p, es, et)
    return dict(p=p, eta_outer=es, eta_inner=et, q=q, marginal_q=qm,
                conditional_q=qc, inner_optimal_values=inner_best,
                optimal_risk_score=value, true_law_risk_score=truth,
                risk_score_improvement=value - truth,
                total_variation=.5 * math.fsum(abs(a - b) for ra, rb in zip(p, q) for a, b in zip(ra, rb)),
                calibrated_distribution_claim=False)
