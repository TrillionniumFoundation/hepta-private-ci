"""Finite-window first-passage renewal with a deterministic refractory time.

The first spike has no preceding refractory interval. Parameters stay constant
within the observation window. Outputs are expected counts and flux, not sample
paths, a recurrent-cell marginal closure, or an exact moving-boundary law.
"""

from fractions import Fraction
import math

import torch

MAX_TERMS = 65
PARAMETER_ORDER = ("x", "mu", "sigma", "refractory", "time")
LIMITS = ((0.125, 2.), (-2., 2.), (0.125, 2.), (0.125, 2.), (0., 8.))


def _validate(parameters):
    if (not isinstance(parameters, torch.Tensor)
            or parameters.layout != torch.strided
            or parameters.device.type != "cpu"
            or parameters.dtype != torch.float64
            or tuple(parameters.shape) != (5,)
            or not bool(torch.isfinite(parameters.detach()).all())):
        raise ValueError("five finite strided CPU float64 parameters required")
    for index, (value, bounds) in enumerate(zip(parameters.detach().tolist(), LIMITS)):
        exact = Fraction(value)
        if abs(exact.numerator).bit_length() > 128 or exact.denominator.bit_length() > 128:
            raise ValueError("stored parameters exceed the 128-bit Fraction profile")
        lower, upper = bounds
        if value < lower or value > upper or (index == 4 and value == 0):
            raise ValueError(PARAMETER_ORDER[index] + " outside the declared domain")


def renewal(parameters):
    """Differentiable expected count, event rate and first-spike probability.

    All five original tensor coordinates retain their graph. A fixed 65-term
    layout covers T<=8 and refractory>=1/8. At nonpositive residual time each
    term and all its real derivatives vanish because x and sigma stay positive.
    Underflow and special-function rounding are not outwardly enclosed.
    """
    _validate(parameters)
    x, mu, sigma, refractory, time = parameters.unbind()
    n = parameters.new_tensor(tuple(range(1, MAX_TERMS + 1)))
    elapsed = time - (n - 1) * refractory
    active = elapsed > 0
    safe_time = torch.where(active, elapsed, torch.ones_like(elapsed))
    distance = n * x
    root_time = torch.sqrt(safe_time)
    a = (-distance - mu * safe_time) / (sigma * root_time)
    b = (-distance + mu * safe_time) / (sigma * root_time)
    probability_a = .5 * torch.erfc(-a / math.sqrt(2.))
    log_probability_b = -2 * mu * distance / sigma.square() + torch.special.log_ndtr(b)
    raw_cdf = probability_a + torch.exp(log_probability_b)
    log_density = (torch.log(distance) - torch.log(sigma)
                   - .5 * math.log(2 * math.pi) - 1.5 * torch.log(safe_time)
                   - (distance + mu * safe_time).square() / (2 * sigma.square() * safe_time))
    probabilities = torch.where(active, raw_cdf, torch.zeros_like(raw_cdf))
    densities = torch.where(active, torch.exp(log_density), torch.zeros_like(log_density))
    count, flux = probabilities.sum(), densities.sum()
    if not bool(torch.isfinite(torch.stack((count, flux)).detach()).all()):
        raise ArithmeticError("nonfinite renewal output")
    return {"expected_count": count, "event_rate": flux,
            "first_spike_probability": probabilities[0],
            "tail_count_probabilities": probabilities, "arrival_densities": densities,
            "residual_times": elapsed, "active_terms": active,
            "parameter_order": PARAMETER_ORDER}


def boundary_renewal(parameters):
    """Compose a fixed-in-window boundary and reset value with the readout.

    Input order is (boundary, reset_value, mu, sigma, refractory, time).
    This preserves the boundary/reset tensor graph through log(V)-log(B).
    It does not solve a financial boundary root or a time-moving boundary law.
    """
    if (not isinstance(parameters, torch.Tensor)
            or parameters.layout != torch.strided
            or parameters.device.type != "cpu"
            or parameters.dtype != torch.float64
            or tuple(parameters.shape) != (6,)
            or not bool(torch.isfinite(parameters.detach()).all())):
        raise ValueError("six finite strided CPU float64 boundary parameters required")
    numbers = parameters.detach().tolist()
    for value in numbers:
        exact = Fraction(value)
        if abs(exact.numerator).bit_length() > 128 or exact.denominator.bit_length() > 128:
            raise ValueError("stored boundary parameters exceed the 128-bit Fraction profile")
    if not .125 <= numbers[0] <= 128. or not .125 <= numbers[1] <= 1024.:
        raise ValueError("boundary/reset value outside the declared positive box")
    log_margin = parameters[1].log() - parameters[0].log()
    composed = torch.cat((log_margin.reshape(1), parameters[2:]))
    output = renewal(composed)
    output["log_margin"] = log_margin
    output["parameter_order"] = ("boundary", "reset_value", "mu", "sigma", "refractory", "time")
    return output


def invert_drift(template, target, *, iterations=56):
    """Bracketed scalar drift programming, with no backward or optimizer.

    Only mu is replaced. The mathematical operator is strictly decreasing in mu.
    Recorded FP evaluations provide a numerical proposal, not a certified root
    interval. The caller supplies the desired expected-count target.
    """
    _validate(template)
    if template.requires_grad:
        raise ValueError("inverse template is fixed and must not require a graph")
    if type(target) is not float or not math.isfinite(target):
        raise ValueError("finite Python-float target required")
    if type(iterations) is not int or not 1 <= iterations <= 64:
        raise ValueError("fixed integer iteration budget in [1,64] required")
    records = []

    def evaluate(drift):
        candidate = template.clone()
        candidate[1] = drift
        with torch.no_grad():
            value = float(renewal(candidate)["expected_count"])
        records.append({"mu": drift, "expected_count": value})
        return value

    lo, hi = -2., 2.
    upper_value, lower_value = evaluate(lo), evaluate(hi)
    if not lower_value <= target <= upper_value:
        raise ValueError("target outside the evaluated drift-box range")
    if target == upper_value:
        selected, status = lo, "stored_endpoint_match"
    elif target == lower_value:
        selected, status = hi, "stored_endpoint_match"
    else:
        selected, status = None, "iteration_budget_reached"
        for _ in range(iterations):
            middle = (lo + hi) / 2
            if middle == lo or middle == hi:
                status = "stored_bracket_precision_exhausted"
                break
            value = evaluate(middle)
            if value == target:
                selected, status = middle, "stored_output_match"
                break
            if value > target:
                lo = middle
            else:
                hi = middle
        if selected is None:
            selected = (lo + hi) / 2
    achieved = evaluate(selected)
    return {"mu": selected, "target": target, "achieved_count": achieved,
            "stored_residual": achieved - target, "bracket": (lo, hi),
            "status": status, "forward_evaluations": len(records),
            "evaluations": records, "backward_calls": 0, "optimizer_updates": 0,
            "scope": "constant-window scalar drift proposal; no exact FP root or generalization guarantee"}
