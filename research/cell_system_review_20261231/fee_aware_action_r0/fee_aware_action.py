"""Fee-aware Q16 actions under a declared conditional Bernoulli law; no owner effects."""
from fractions import Fraction as F
import hashlib
import importlib.util
from pathlib import Path

path = Path(__file__).resolve().parent.parent / "full_cost_risk_gate_r0/full_cost_gate.py"
if hashlib.sha256(path.read_bytes()).hexdigest() != "cf79d67880d5da2d51f6affcfe61bc9b796a1421a96f1d8d849be6354537dd03":
    raise ValueError("frozen numerical dependency changed")
spec = importlib.util.spec_from_file_location("fee_aware_full_cost_reference", path)
G = importlib.util.module_from_spec(spec)
spec.loader.exec_module(G)
K = G.A.ACTION_Q


def multiplier(word, sign, fee):
    z = F(word, K)
    return 1 + sign*z - fee*abs(z)


def expected_gain(q, fee, candidate, baseline):
    intervals = []
    for sign in (-1, 1):
        a, b = multiplier(candidate, sign, fee), multiplier(baseline, sign, fee)
        G.need(a > 0 and b > 0, "nonpositive wealth multiplier")
        ratio = a/b
        intervals.append(G.L.log_ratio(ratio.numerator, ratio.denominator))
    return G.L.weighted_sum(intervals, [((1-q).numerator, (1-q).denominator),
                                          (q.numerator, q.denominator)])


def select_q16(q, fee, baseline):
    G.need(type(q) is F and 0 < q < 1 and type(fee) is F and 0 <= fee <= 1,
           "exact interior probability and nonnegative fee required")
    G.need(type(baseline) is int and -K < baseline < K, "strict interior Q16 baseline required")
    G.need(min(multiplier(baseline, y, fee) for y in (-1, 1)) > 0, "infeasible baseline")
    signal = 2*q-1
    optimum = F(0) if abs(signal) <= fee else (signal-(fee if signal > 0 else -fee))/(1-fee*fee)
    scaled = K*optimum
    left, right = scaled // 1, -((-scaled) // 1)
    feasible = [w for w in sorted({left, right}) if -K < w < K
                and min(multiplier(w, y, fee) for y in (-1, 1)) > 0]
    G.need(bool(feasible), "no feasible adjacent Q16 action")
    comparison = (0, 0)
    status, chosen, optimal = "baseline_is_discrete_optimum", feasible[0], True
    if len(feasible) == 2:
        comparison = expected_gain(q, fee, feasible[1], feasible[0])
        if comparison[0] > 0:
            chosen = feasible[1]
        elif comparison[1] < 0:
            chosen = feasible[0]
        else:
            chosen, status, optimal = baseline, "ambiguous_neighbors_retain_baseline", False
    improvement = expected_gain(q, fee, chosen, baseline)
    if chosen != baseline:
        if improvement[0] > 0:
            status = "strict_declared_model_improvement"
        else:
            chosen, status, optimal = baseline, "ambiguous_gain_retain_baseline", False
            improvement = (0, 0)
    return {"probability": G.encoded(q), "fee": G.encoded(fee),
            "continuous_optimum": G.encoded(optimum), "feasible_adjacent_words": feasible,
            "adjacent_comparison_q128": list(map(str, comparison)), "baseline_action_word": baseline,
            "selected_action_word": chosen, "model_gain_q128": list(map(str, improvement)),
            "status": status, "proved_discrete_optimum_under_declared_law": optimal}
