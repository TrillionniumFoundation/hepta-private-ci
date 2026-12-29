"""Independent small-domain reference. Never imports candidate modules.

Variance uses all unordered atom pairs; logcosh uses log(cosh(x)) on [-2,0].
The reference solves values only and never uses candidate partials.
"""
import math
from .config import BISECTION_CAP, ROOT_TOLERANCE


def value(node, evidence, label):
    evidence.bump("reference_nodes")
    state = {"label": label, "node": node, "history": []}
    evidence.active_reference = state
    evidence.record("reference_begin", {"label": label, "node": node})
    p, y = node["probabilities"], node["continuations"]
    if len(p) != len(y) or not 1 <= len(p) <= 8:
        raise ValueError("fixed reference supports one to eight paired atoms")
    if any(not math.isfinite(x) or x < 0 for x in p) or abs(sum(p)-1.0) > 1e-12:
        raise ValueError("reference probability mass")
    bound = node["bound"]
    if bound > 2 or bound <= 0 or any(not -bound <= x <= 0 for x in y):
        raise ValueError("reference value domain")
    delta, rho, lam, beta = (node[k] for k in ("delta", "rho", "lam", "beta"))
    if not (delta > 0 and 0 <= lam < rho and beta >= 0 and beta*bound <= 1):
        raise ValueError("reference driver domain")
    mean = sum(pi*yi for pi, yi in zip(p, y))
    variance = sum(p[i]*p[j]*(y[i]-y[j])**2
                   for i in range(len(p)) for j in range(i+1, len(p)))
    scale = math.sqrt(1.0+variance/delta)
    rhs = mean-beta*delta*(scale-1.0)+node["additive_reward"]
    a, b = 1.0+delta*rho, delta*lam

    def h(x):
        evidence.bump("reference_h_evaluations")
        result = a*x+b*math.log(math.cosh(x))
        if not math.isfinite(result):
            raise ArithmeticError("nonfinite independent H")
        return result

    state.update({"mean": mean, "pairwise_variance": variance, "rhs": rhs})
    if rhs == 0.0 or lam == 0.0:
        evidence.bump("reference_closed_roots")
        result = 0.0 if rhs == 0.0 else rhs/a
        residual = h(result)-rhs
        state["kind"] = "zero_rhs" if rhs == 0.0 else "linear_driver"
        state["bracket"] = (result, result)
    else:
        evidence.bump("reference_implicit_roots")
        lo, hi = -bound, 0.0
        hlo, hhi = h(lo), h(hi)
        if not hlo <= rhs <= hhi:
            raise ArithmeticError("independent H root not bracketed")
        state["kind"] = "bounded_bisection"
        for _ in range(BISECTION_CAP):
            evidence.deadline()
            mid = lo+(hi-lo)/2.0
            if mid == lo or mid == hi:
                break
            hm = h(mid)
            evidence.bump("reference_bisection_updates")
            state["history"].append((lo, hi, mid, hm))
            if hm < rhs:
                lo, hlo = mid, hm
            else:
                hi, hhi = mid, hm
        if abs(hlo-rhs) < abs(hhi-rhs):
            result, residual = lo, hlo-rhs
        else:
            result, residual = hi, hhi-rhs
        state["bracket"] = (lo, hi)
        state["h_bracket"] = (hlo, hhi)
    if not math.isfinite(result) or not -bound <= result <= 0:
        raise ArithmeticError("independent root outside range")
    state.update({"value": result, "residual": residual})
    if abs(residual) > ROOT_TOLERANCE:
        raise ArithmeticError("independent root residual exceeds fixed tolerance")
    evidence.record("reference_return", state)
    evidence.active_reference = None
    return result


def score(kind, row, event, evidence, label):
    evidence.bump("reference_score_calls")
    if kind == "log":
        peak = max(row)
        weights = [math.exp(x-peak) for x in row]
        probabilities = [x/sum(weights) for x in weights]
        loss = -math.log(probabilities[event])
    elif kind == "brier":
        loss = sum((p-(1 if j == event else 0))**2 for j, p in enumerate(row))
    else:
        raise ValueError("fixed proper-score reference kind")
    if not math.isfinite(loss):
        raise ArithmeticError("nonfinite independent proper score")
    evidence.record("reference_score", {"label": label, "kind": kind,
                                       "row": row, "event": event, "loss": loss})
    return loss
