"""Bounded full-vocabulary F64 proposals; all lower bounds are diagnostics."""
import math
import time
import numpy as np


class BudgetStop(RuntimeError):
    pass


class Budget:
    def __init__(self, started, maximum=512, seconds=108.0, reserve=24):
        self.started, self.maximum = started, maximum
        self.seconds, self.reserve = seconds, reserve
        self.full_evaluations = 0
        self.phases = {}
        self.inverse_products = 0
        self.trial_proposals = 0
        self.observer = None

    def check(self, final=False):
        limit = self.maximum if final else self.maximum - self.reserve
        if self.full_evaluations >= limit:
            raise BudgetStop("complete-evaluation budget reached")
        seconds = self.seconds if final else self.seconds - 12.0
        if time.perf_counter() - self.started >= seconds:
            raise BudgetStop("cooperative wall budget reached")

    def charge(self, phase, final=False):
        self.check(final)
        self.full_evaluations += 1
        self.phases[phase] = self.phases.get(phase, 0) + 1
        if self.observer is not None:
            self.observer(phase, self.record())

    def record(self):
        return {"complete_evaluations": self.full_evaluations,
                "complete_evaluation_limit": self.maximum,
                "reserved_final_evaluations": self.reserve,
                "phase_evaluations": dict(self.phases),
                "inverse_products": self.inverse_products,
                "trial_proposals": self.trial_proposals,
                "cooperative_seconds": self.seconds,
                "elapsed_seconds": time.perf_counter() - self.started}


def evaluate(z, q, labels, v, multiplier, budget, phase, final=False):
    budget.charge(phase, final)
    logits = z + v
    shift = np.max(logits, axis=1)
    weights = np.exp(logits - shift[:, None])
    rows = np.arange(len(q))
    target_weights = weights[rows, labels].copy()
    weights[rows, labels] = 0.0
    rival_mass = np.sum(weights, axis=1)
    if not np.all(rival_mass > 0):
        raise FloatingPointError("rival mass underflow; no exact-zero substitution")
    log_odds = np.log(rival_mass) - (logits[rows, labels] - shift)
    losses = np.logaddexp(0.0, log_odds)
    partition = rival_mass + target_weights
    p = weights / partition[:, None]
    g = p.copy()
    g[rows, labels] = -rival_mass / partition
    p[rows, labels] = target_weights / partition
    r = v / q[:, None] + multiplier * g
    norms = np.sqrt(np.sum(r * r, axis=1))
    grad_norms = np.sqrt(np.sum(g * g, axis=1))
    errors = q * norms
    below = np.minimum(math.sqrt(2) * errors, grad_norms * errors)
    above = np.minimum(math.sqrt(2) * errors, grad_norms * errors + 0.25 * errors * errors)
    energy = float(np.sum(v * v / (2 * q[:, None])))
    loss = float(np.sum(losses))
    penalty = float(np.sum(q * norms * norms) / 2)
    whitened = float(np.max(np.abs(r) * np.sqrt(q)[:, None]))
    if not all(math.isfinite(x) for x in (energy, loss, penalty, whitened)):
        raise FloatingPointError("nonfinite proposal arithmetic")
    return {"loss": loss, "energy": energy, "p": p, "g": g, "r": r,
            "penalty": penalty, "stationarity": whitened,
            "loss_lower": max(0.0, loss - float(np.sum(below))),
            "loss_upper": loss + float(np.sum(above)),
            "objective": energy + multiplier * loss,
            "losses": losses}


def inverse(q, p, multiplier, x, budget):
    budget.inverse_products += 1
    tau = multiplier * q[:, None]
    t = 1.0 + tau * p
    pt = p / t
    denominator = np.sum(pt, axis=1)
    if not np.all(np.isfinite(denominator) & (denominator > 0)):
        raise FloatingPointError("Hessian positive denominator unresolved")
    return q[:, None] * (x / t + pt * (
        tau[:, 0] * np.sum(pt * x, axis=1) / denominator)[:, None])


def zero_sum(v):
    return v - np.mean(v, axis=1, keepdims=True)


def prox(z, q, labels, multiplier, initial, budget, progress):
    v = zero_sum(initial)
    value = evaluate(z, q, labels, v, multiplier, budget, "dense_prox")
    status, steps, fallbacks = "iteration_budget", 0, 0
    for _ in range(16):
        progress.update(v=v, multiplier=multiplier)
        width = value["loss_upper"] - value["loss_lower"]
        if (value["stationarity"] <= 5e-8 and width <= 2e-8
                and value["penalty"] <= max(1e-14, 1e-10 * value["energy"])):
            status = "residual_budget_met"
            break
        step = -inverse(q, value["p"], multiplier, value["r"], budget)
        slope = float(np.sum(step * value["r"]))
        if not math.isfinite(slope) or slope >= 0:
            step = -value["r"] / (1 / q[:, None] + multiplier / 2)
            slope = float(np.sum(step * value["r"]))
            fallbacks += 1
        accepted = False
        for backtrack in range(12):
            budget.trial_proposals += 1
            scale = 2.0 ** (-backtrack)
            candidate = zero_sum(v + scale * step)
            trial = evaluate(z, q, labels, candidate, multiplier, budget, "dense_trial")
            if trial["objective"] <= value["objective"] + 1e-4 * scale * slope:
                v, value, accepted = candidate, trial, True
                steps += 1
                break
        if not accepted:
            status = "line_search_resolution"
            break
    progress.update(v=v, multiplier=multiplier)
    return v, value, {"status": status, "steps": steps, "gradient_fallbacks": fallbacks}


def mixing_fraction(loss_upper, slater_loss, alpha):
    boundary = alpha - 1e-8
    if not slater_loss < boundary:
        raise ArithmeticError("Slater margin unavailable")
    if loss_upper <= boundary:
        return 0.0
    value = (loss_upper - boundary) / (loss_upper - slater_loss)
    if not 0 <= value <= 1:
        raise FloatingPointError("invalid fixed mixing fraction")
    return value


def fit(z, q, labels, alpha, initial, initial_multiplier, slater, budget):
    progress = {"v": initial.copy(), "multiplier": initial_multiplier}
    trace, best = [], None
    result = {"trace": trace, "status": "outer_budget", "budget_stopped": False}
    try:
        anchor = evaluate(z, q, labels, slater, 0.0, budget, "dense_slater")
        if anchor["loss"] > alpha / 2:
            raise ArithmeticError("stored full-logit Slater check failed")
        low, high = 0.0, float(np.nextafter(4 * anchor["energy"] / alpha, np.inf))
        high_v, high_value, high_status = prox(
            z, q, labels, high, slater, budget, progress)
        if high_value["loss_upper"] > alpha:
            raise ArithmeticError("diagnostic high endpoint unresolved")
        multiplier = initial_multiplier if 0 < initial_multiplier < high else high / 2
        warm = initial
        for iteration in range(32):
            v, value, local = prox(z, q, labels, multiplier, warm, budget, progress)
            t = mixing_fraction(value["loss_upper"], anchor["loss"], alpha)
            upper = (1 - t) * value["energy"] + t * anchor["energy"]
            lower = value["energy"] + multiplier * (value["loss"] - alpha) - value["penalty"]
            predicted_gap = upper - lower
            derivative = float(np.sum(value["g"] * inverse(
                q, value["p"], multiplier, value["g"], budget)))
            trace.append({"iteration": iteration, "lambda": multiplier,
                "loss": value["loss"], "diagnostic_loss_lower": value["loss_lower"],
                "diagnostic_loss_upper": value["loss_upper"],
                "diagnostic_dual_lower": lower, "predicted_mixed_energy_upper": upper,
                "predicted_gap": predicted_gap, "negative_derivative": derivative,
                "stationarity": value["stationarity"], "prox": local,
                "evaluations_so_far": budget.full_evaluations})
            if best is None or predicted_gap < best["predicted_gap"]:
                best = {"v": v.copy(), "multiplier": multiplier,
                        "predicted_gap": predicted_gap}
            if (0 <= predicted_gap <= 1e-7 * max(abs(upper), 1e-30)
                    and value["stationarity"] <= 5e-8):
                result["status"] = "predicted_gap_stop"
                break
            if value["loss_lower"] > alpha:
                low = multiplier
            elif value["loss_upper"] <= alpha:
                high, high_v = multiplier, v
            else:
                # The interval is diagnostic; never force a sign through ambiguity.
                result["status"] = "ambiguous_boundary"
                break
            proposal = multiplier + (value["loss"] - alpha) / derivative if derivative > 0 else math.nan
            guard = 0.05 * (high - low)
            if not math.isfinite(proposal) or not low + guard < proposal < high - guard:
                proposal = (low + high) / 2
            warm, multiplier = v, proposal
        result["high_endpoint_status"] = high_status
    except (BudgetStop, ArithmeticError, FloatingPointError) as error:
        result.update(status=type(error).__name__, error=str(error),
                      budget_stopped=isinstance(error, BudgetStop))
    chosen = best if best is not None else progress
    result.update(v=chosen["v"], multiplier=chosen["multiplier"])
    return result


def finish(z, q, labels, alpha, v, multiplier, slater, budget, phase):
    point = evaluate(z, q, labels, v, multiplier, budget, phase + "_before", True)
    anchor = evaluate(z, q, labels, slater, 0.0, budget, phase + "_slater", True)
    if anchor["loss"] > alpha / 2:
        raise ArithmeticError("final Slater margin check failed")
    t = mixing_fraction(point["loss"], anchor["loss"], alpha)
    saved = (1 - t) * v + t * slater
    return saved, {"mixing": t, "reserved_loss_margin": 1e-8,
                   "point_loss": point["loss"],
                   "point_penalty": point["penalty"]}
