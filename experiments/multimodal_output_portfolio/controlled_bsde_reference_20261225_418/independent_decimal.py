"""Independent high-precision model and full finite-policy enumeration.

This file imports neither binary64 implementation. Posterior updates use joint
target/history likelihoods, and innovation increments use standardized Bernoulli
points. Roots use a fixed-count bisection, not the primary Newton iteration.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, getcontext
from fractions import Fraction
import math

D = Decimal


def dec(value) -> Decimal:
    if isinstance(value, Fraction):
        return D(value.numerator) / D(value.denominator)
    return D(str(value))


def tanh(value: Decimal) -> Decimal:
    e = (2 * value).exp()
    return (e - 1) / (e + 1)


def sqrt_fraction(h: Fraction) -> Fraction:
    n, d = math.isqrt(h.numerator), math.isqrt(h.denominator)
    if h <= 0 or n * n != h.numerator or d * d != h.denominator:
        raise ValueError("positive rational-square step required")
    return Fraction(n, d)


@dataclass(frozen=True)
class DState:
    x: Decimal
    preference: Decimal
    beta: Fraction
    budget: Fraction


def coefficients(state: DState, action: int) -> dict:
    p = tanh(state.preference)
    return {
        "bx": D(2 * action - 1) * p / 20,
        "sx": D(3 + 3 * action) / 5,
        "bp": D(2 * action - 1) / 10 - p / 5,
        "sp": D(2 + action) / 20,
        "r": D(".1") + D(".02") * p,
        "kappa": D(".04") + D(".01") * p,
        "amplitude": D(".1") + D(".02") * p,
        "q": -D(1 + action) / 100,
    }


def terminal(state: DState) -> Decimal:
    u = (1 + tanh(state.x)) / 2
    r0, r1 = 1 - u * u, 1 - (u - 1) ** 2
    b = dec(state.beta)
    return -((1 - b) * (-2 * r0).exp() + b * (-2 * r1).exp()).ln() / 2 - D(".001")


def branch(state: DState, action: int, sign: int, h: Fraction,
           joint: tuple[Fraction, Fraction]) -> tuple[DState, dict]:
    # Direct hidden-target likelihood multiplication, with no copied primary posterior.
    sh = sqrt_fraction(h)
    hs = (0, 0) if action == 0 else (-2, 2)
    minus_law = tuple((1 - sh * hs[i]) / 2 for i in (0, 1))
    plus_law = tuple((1 + sh * hs[i]) / 2 for i in (0, 1))
    old_mass = sum(joint)
    pplus = sum(joint[i] * plus_law[i] for i in (0, 1)) / old_mass
    pminus = 1 - pplus
    law = minus_law if sign == -1 else plus_law
    new_joint = tuple(joint[i] * law[i] for i in (0, 1))
    bnext = new_joint[1] / sum(new_joint)
    dw = -(dec(h * pplus / pminus)).sqrt() if sign == -1 else (dec(h * pminus / pplus)).sqrt()
    c = coefficients(state, action)
    child = DState(state.x + dec(h) * c["bx"] + c["sx"] * dw,
                   state.preference + dec(h) * c["bp"] + c["sp"] * dw,
                   bnext, state.budget - (1 + action))
    return child, {"pplus": pplus, "mass": pminus if sign == -1 else pplus,
                   "joint": new_joint, "dw": dw, "target_law": law}


def root_bisection(rhs: Decimal, h: Decimal, r: Decimal, kappa: Decimal) -> Decimal:
    lo, hi = -abs(rhs) - 1, abs(rhs) + 1
    for _ in range(4 * getcontext().prec + 16):
        mid = (lo + hi) / 2
        residual = (1 + h * r) * mid + h * kappa * mid ** 3 - rhs
        if residual < 0:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def kernel(vminus: Decimal, vplus: Decimal, pplus: Fraction, h: Fraction, c: dict) -> dict:
    ph, pm, pp = dec(h), dec(1 - pplus), dec(pplus)
    mean = pm * vminus + pp * vplus
    z = (pm * pp / ph).sqrt() * (vplus - vminus)
    t = tanh(z)
    rhs = mean + ph * c["q"] - ph * c["amplitude"] * t * t
    value = root_bisection(rhs, ph, c["r"], c["kappa"])
    denominator = 1 + ph * c["r"] + 3 * ph * c["kappa"] * value * value
    slope = 2 * c["amplitude"] * (ph * pm * pp).sqrt() * t * (1 - t * t)
    return {"value": value, "mean": mean, "z": z,
            "dminus": (pm + slope) / denominator,
            "dplus": (pp - slope) / denominator,
            "derivative_sum": 1 / denominator,
            "residual": (1 + ph * c["r"]) * value + ph * c["kappa"] * value ** 3 - rhs}


def enumerate_case(initial: dict, budget: Fraction, h: Fraction, steps: int, progress=None) -> dict:
    root = DState(dec(Fraction(initial["x"])), D(1) / 5, Fraction(initial["beta"]), budget)
    nodes = {}
    stats = {"kernel_calls": 0, "min_child_derivative": D(1),
             "max_derivative_sum": D(0), "max_root_residual": D(0)}

    def walk(state: DState, left: int, path: str, joint: tuple[Fraction, Fraction]) -> list:
        emission = terminal(state)
        candidates = [{"word": "E", "value": emission}]
        if path == "root" and progress is not None:
            progress(0, "E", emission)
        for action in (0, 1):
            if left == 0 or state.budget < 1 + action:
                continue
            minus, mm = branch(state, action, -1, h, joint)
            plus, mp = branch(state, action, 1, h, joint)
            lower = walk(minus, left - 1, path + f"/{action}m", mm["joint"])
            upper = walk(plus, left - 1, path + f"/{action}p", mp["joint"])
            c = coefficients(state, action)
            for lm in lower:
                for lp in upper:
                    k = kernel(lm["value"], lp["value"], mp["pplus"], h, c)
                    stats["kernel_calls"] += 1
                    stats["min_child_derivative"] = min(stats["min_child_derivative"], k["dminus"], k["dplus"])
                    stats["max_derivative_sum"] = max(stats["max_derivative_sum"], k["derivative_sum"])
                    stats["max_root_residual"] = max(stats["max_root_residual"], abs(k["residual"]))
                    word = f"A{action}({lm['word']},{lp['word']})"
                    candidates.append({"word": word, "value": k["value"]})
                    if path == "root" and progress is not None:
                        progress(len(candidates) - 1, word, k["value"])
        best = max(range(len(candidates)), key=lambda i: (candidates[i]["value"], -i))
        values = sorted((x["value"] for x in candidates), reverse=True)
        nodes[path] = {"x": state.x, "preference": state.preference, "beta": state.beta,
                       "budget_units": state.budget, "steps_left": left,
                       "joint_target_history": joint, "terminal": emission,
                       "policy_count": len(candidates), "best_index": best,
                       "best_policy": candidates[best]["word"], "best_value": candidates[best]["value"],
                       "first_second_gap": values[0] - values[1] if len(values) > 1 else None}
        return candidates

    policies = walk(root, steps, "root", (1 - root.beta, root.beta))
    return {"nodes": nodes, "policies": policies, "statistics": stats}


def smooth_phi(t: Decimal, x: Decimal, p: Decimal, beta: Decimal, budget: Decimal) -> Decimal:
    return (D(2) / 5 + t / 10 + x / 10 + p / 20 + 7 * beta / 100 + budget / 50
            + x * x / 50 + p * p / 100 + 3 * beta * beta / 100
            + x * beta / 200 + p * beta / 250 + x * p / 500 + x ** 4 / 1000)


def local_probe(action: int, h: Fraction) -> dict:
    t, x, pref, b, reserve = D(1) / 10, D(1) / 5, -D(3) / 10, Fraction(1, 3), D(2) / 5
    state = DState(x, pref, b, Fraction(2, 5) / h)
    joint = (1 - b, b)
    minus, mm = branch(state, action, -1, h, joint)
    plus, mp = branch(state, action, 1, h, joint)
    c, bh, ph = coefficients(state, action), dec(b), dec(h)
    cost = 1 + action
    vm = smooth_phi(t + ph, minus.x, minus.preference, dec(minus.beta), reserve - ph * cost)
    vp = smooth_phi(t + ph, plus.x, plus.preference, dec(plus.beta), reserve - ph * cost)
    k = kernel(vm, vp, mp["pplus"], h, c)
    phi = smooth_phi(t, x, pref, bh, reserve)
    h0, h1 = (0, 0) if action == 0 else (-2, 2)
    average = (1 - bh) * h0 + bh * h1
    db = bh * (h1 - average)
    gx = D(1) / 10 + x / 25 + bh / 200 + pref / 500 + x ** 3 / 250
    gp = D(1) / 20 + pref / 50 + bh / 250 + x / 500
    gb = D(7) / 100 + 3 * bh / 50 + x / 200 + pref / 250
    hxx = D(1) / 25 + 3 * x * x / 250
    generator_phi = (D(1) / 10 + c["bx"] * gx + c["bp"] * gp - D(cost) / 50
                     + (hxx * c["sx"] ** 2 + D(1) / 50 * c["sp"] ** 2 + D(3) / 50 * db ** 2
                        + D(1) / 250 * c["sx"] * c["sp"]
                        + D(1) / 100 * c["sx"] * db + D(1) / 125 * c["sp"] * db) / 2)
    z0 = c["sx"] * gx + c["sp"] * gp + db * gb
    f0 = c["q"] - c["r"] * phi - c["kappa"] * phi ** 3 - c["amplitude"] * tanh(z0) ** 2
    pm, pp, dm, dp = dec(mm["mass"]), dec(mp["mass"]), mm["dw"], mp["dw"]
    denom = (1 - ph * average * average).sqrt()
    moment_errors = {
        "mean": pm * dm + pp * dp,
        "variance": pm * dm ** 2 + pp * dp ** 2 - ph,
        "third": pm * dm ** 3 + pp * dp ** 3 + 2 * ph ** 2 * average / denom,
        "fourth": pm * dm ** 4 + pp * dp ** 4 - ph ** 2 * (1 + 3 * ph * average ** 2) / (1 - ph * average ** 2),
        "posterior_minus": dec(minus.beta - b) - db * dm / denom,
        "posterior_plus": dec(plus.beta - b) - db * dp / denom,
        "z_identity": k["z"] - (pm * vm * dm + pp * vp * dp) / ph,
    }
    exact_bayes = mm["mass"] * minus.beta + mp["mass"] * plus.beta - b
    return {"action": action, "h": h, "pplus": mp["pplus"],
            "posterior_minus": minus.beta, "posterior_plus": plus.beta,
            "phi": phi, "mean": k["mean"], "z_h": k["z"], "z_limit": z0,
            "generator_phi": generator_phi, "driver_limit": f0, "implicit_value": k["value"],
            "local_error_over_h2": (k["value"] - phi - ph * (generator_phi + f0)) / (ph * ph),
            "mean_error_over_h2": (k["mean"] - phi - ph * generator_phi) / (ph * ph),
            "z_error_over_h": (k["z"] - z0) / ph,
            "moment_errors": moment_errors, "exact_bayes_martingale_error": exact_bayes}


def negative_controls() -> dict:
    h, m, z = Fraction(1, 64), D(2) / 5, D(7) / 10
    ph = dec(h)
    c = {"r": D(1) / 10, "kappa": D(1) / 25, "amplitude": D(1) / 10, "q": -D(1) / 100}
    correct = kernel(m - ph.sqrt() * z, m + ph.sqrt() * z, Fraction(1, 2), h, c)
    wrong_rhs = m + ph * c["q"] - ph * c["amplitude"] * tanh(ph.sqrt() * z) ** 2
    wrong = root_bisection(wrong_rhs, ph, c["r"], c["kappa"])
    posterior = Fraction(1, 2) * Fraction(3, 4) / Fraction(1, 2)
    return {"missing_Z_normalization": {
                "correct_value": correct["value"], "wrong_value": wrong,
                "absolute_generator_gap": abs(wrong - correct["value"]) / ph},
            "frozen_prior_after_signal": {"correct_posterior": posterior,
                "wrong_posterior": Fraction(1, 2), "gap": abs(posterior - Fraction(1, 2))},
            "double_running_charge": {"extra_charge": D(1) / 16 * D(2) / 100,
                "meaning": "a second outer charge after q already includes the same current fee"}}
