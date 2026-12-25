"""Full HX equity plus its own fixed-half-line reset process.

Scalar reference with explicit total derivatives. No finite differences,
autograd, state discretization, or cost fitting occurs in this module.
"""
from dataclasses import dataclass
import math

import mpmath as mp
import numpy as np

from hx_price_gradient_v3 import NAMES
from hx_price_gradient_v4 import (
    NumericalDomainError, equity_with_gradient, high_precision_boundary,
)
from finite_renewal.renewal import Model, evaluate as renewal_evaluate


PHYSICAL_PARAMETERS = tuple(NAMES) + ("reset_gap", "refractory_delay")
ALL_COORDINATES = PHYSICAL_PARAMETERS + ("intervention_cost", "input")
DIMENSION = len(ALL_COORDINATES)
INDEX = {name: index for index, name in enumerate(ALL_COORDINATES)}


@dataclass
class Jet:
    value: float
    gradient: np.ndarray

    @classmethod
    def constant(cls, value):
        return cls(float(value), np.zeros(DIMENSION, dtype=float))

    @classmethod
    def variable(cls, value, name):
        gradient = np.zeros(DIMENSION, dtype=float)
        gradient[INDEX[name]] = 1.0
        return cls(float(value), gradient)

    def other(self, value):
        return value if isinstance(value, Jet) else self.constant(value)

    def __add__(self, value):
        other = self.other(value)
        return Jet(self.value + other.value, self.gradient + other.gradient)
    __radd__ = __add__

    def __neg__(self):
        return Jet(-self.value, -self.gradient)

    def __sub__(self, value):
        return self + -self.other(value)

    def __rsub__(self, value):
        return self.other(value) + -self

    def __mul__(self, value):
        other = self.other(value)
        return Jet(self.value * other.value,
                   self.gradient * other.value + other.gradient * self.value)
    __rmul__ = __mul__

    def __truediv__(self, value):
        other = self.other(value)
        quotient = self.value / other.value
        return Jet(quotient, (self.gradient - quotient * other.gradient) / other.value)

    def __rtruediv__(self, value):
        return self.other(value) / self

    def exp(self):
        value = math.exp(self.value)
        return Jet(value, value * self.gradient)

    def expm1(self):
        return Jet(math.expm1(self.value), math.exp(self.value) * self.gradient)


def _hx_jet(result, *, reset=False):
    gradient = np.zeros(DIMENSION, dtype=float)
    for name in NAMES:
        gradient[INDEX[name]] = result["parameter_gradient"][name]
    gradient[INDEX["reset_gap" if reset else "input"]] = result["input_derivative"]
    return Jet(result["price"], gradient)


def _initial_gap(parameters, result, log_margin, physical_value):
    if log_margin is not None:
        return Jet.variable(log_margin, "input")
    audit = high_precision_boundary(parameters)
    context = mp.mp.clone()
    context.dps = 96
    boundary = context.mpf(audit.boundary)
    gradient = np.zeros(DIMENSION, dtype=float)
    for name, derivative in zip(NAMES, audit.gradient):
        gradient[INDEX[name]] = float(-context.mpf(derivative) / boundary)
    gradient[INDEX["input"]] = float(1 / context.mpf(float(physical_value)))
    # v4 already formed log(V/b) in high precision before this conversion.
    return Jet(result["actual_log_margin"], gradient)


def _rate_root(rate, drift, volatility):
    variance = volatility.value * volatility.value
    root = math.sqrt(drift.value * drift.value + 2 * variance * rate.value)
    # Avoid cancellation for a strongly negative log drift.
    beta = ((root + drift.value) / variance if drift.value >= 0
            else 2 * rate.value / (root - drift.value))
    gradient = (beta * drift.gradient + rate.gradient
                - volatility.value * beta * beta * volatility.gradient) / root
    return Jet(beta, gradient)


def _serialize_scalar(value, parameter_names, direction):
    if not (math.isfinite(value.value) and np.isfinite(value.gradient).all()):
        raise NumericalDomainError("Nonfinite regenerative value or derivative")
    result = {
        "value": float(value.value),
        "parameter_gradient": {name: float(value.gradient[INDEX[name]])
                               for name in parameter_names},
        "input_derivative": float(value.gradient[INDEX["input"]]),
    }
    if direction is not None:
        result["jvp"] = float(value.gradient @ direction)
    return result


def _serialize_activity(value, gradient, parameter_names, direction):
    if not (np.isfinite(value).all() and np.isfinite(gradient).all()):
        raise NumericalDomainError("Nonfinite event activity or derivative")
    result = {
        "value": np.asarray(value).tolist(),
        "parameter_gradient": {name: gradient[..., INDEX[name]].tolist()
                               for name in parameter_names},
        "input_derivative": gradient[..., INDEX["input"]].tolist(),
    }
    if direction is not None:
        result["jvp"] = (gradient @ direction).tolist()
    return result


def evaluate_cell(parameters, *, reset_gap, refractory_delay,
                  log_margin=None, physical_value=None,
                  cost_mode="matched", intervention_cost=None,
                  times=None, direction=None):
    """Evaluate one fixed-coefficient active cell and its complete first gradient.

    `cost_mode='matched'` derives K=exp(-r*tau)*E(a) and differentiates this
    matching constraint. `cost_mode='independent'` holds a supplied K independent
    of theta/a/tau and returns its separate partial derivative. Initial input is
    either fixed log distance or fixed physical V, exactly as in frozen HX v4.
    An optional direction maps those same coordinate names plus `input` to
    coefficients. Time samples remain fixed during differentiation.
    """
    parameters.validate()
    if (log_margin is None) == (physical_value is None):
        raise ValueError("Supply exactly one initial coordinate")
    if not (math.isfinite(reset_gap) and reset_gap > 0
            and math.isfinite(refractory_delay) and refractory_delay > 0):
        raise ValueError("Positive finite reset log-gap and refractory delay required")
    if cost_mode not in ("matched", "independent"):
        raise ValueError("Cost mode must be matched or independent")
    if cost_mode == "matched" and intervention_cost is not None:
        raise ValueError("Matched mode derives its cost; do not supply independent K")
    if cost_mode == "independent" and (intervention_cost is None
                                       or not math.isfinite(intervention_cost)):
        raise ValueError("Independent cost must be a finite scalar")
    parameter_names = PHYSICAL_PARAMETERS + (("intervention_cost",)
                                             if cost_mode == "independent" else ())
    tangent = None
    if direction is not None:
        allowed = set(parameter_names) | {"input"}
        if set(direction) - allowed:
            raise ValueError("Unrecognized or nonindependent JVP coordinate")
        tangent = np.array([float(direction.get(name, 0.0)) for name in ALL_COORDINATES])
        if not np.isfinite(tangent).all():
            raise ValueError("Finite JVP direction required")

    initial = equity_with_gradient(parameters, log_margin=log_margin,
                                   physical_value=physical_value)
    if initial["actual_log_margin"] <= 0:
        raise ValueError("The regenerative active-cell interface requires initial x > 0")
    reset = equity_with_gradient(parameters, log_margin=reset_gap)
    equity, reset_equity = _hx_jet(initial), _hx_jet(reset, reset=True)
    x = _initial_gap(parameters, initial, log_margin, physical_value)
    boundary_gradient = np.zeros(DIMENSION, dtype=float)
    for name in NAMES:
        boundary_gradient[INDEX[name]] = initial["boundary_gradient"][name]
    boundary = Jet(initial["boundary"], boundary_gradient)
    # Reconstruct the small difference without subtracting rounded V and b.
    # For fixed-V input x was already formed with the audited HP geometry.
    safety_margin = boundary * x.expm1()
    a = Jet.variable(reset_gap, "reset_gap")
    tau = Jet.variable(refractory_delay, "refractory_delay")
    rate = Jet.variable(parameters.r, "r")
    delta = Jet.variable(parameters.delta, "delta")
    sigma = Jet.variable(parameters.sigma, "sigma")
    drift = rate - delta - sigma * sigma / 2
    beta = _rate_root(rate, drift, sigma)
    first_hit = (-beta * x).exp()
    reset_hit = (-beta * a).exp()
    discount = (-rate * tau).exp()
    rho = -(-rate * tau - beta * a).expm1()
    if not math.isfinite(rho.value) or rho.value <= 0:
        raise NumericalDomainError("Positive finite renewal denominator required")
    matched_cost = discount * reset_equity
    if cost_mode == "matched":
        cost = matched_cost
        correction = Jet.constant(0.0)
        value = equity
    else:
        cost = Jet.variable(intervention_cost, "intervention_cost")
        correction = (matched_cost - cost) / rho
        value = equity + first_hit * correction
    event_count = first_hit / rho
    slope = -beta * correction
    scalars = {
        "free_boundary": boundary,
        "physical_safety_margin": safety_margin,
        "equity": equity,
        "reset_equity": reset_equity,
        "matched_cost": matched_cost,
        "applied_cost": cost,
        "first_hit_transform": first_hit,
        "reset_first_hit_transform": reset_hit,
        "discount_factor": discount,
        "renewal_denominator": rho,
        "policy_value": value,
        "discounted_firing_count": event_count,
        "boundary_policy_value": correction,
        "boundary_log_margin_slope": slope,
    }
    failed_conditions = []
    if initial["boundary_cash"] > 0:
        failed_conditions.append("positive_boundary_cash_fails_local_nonnegative_equity_condition")
    if equity.value < 0:
        failed_conditions.append("negative_equity_at_initial_state")
    if reset_equity.value < 0:
        failed_conditions.append("negative_equity_at_reset_state")
    output = {
        "schema": "hepta.hcsn.hx-regenerative-cell.v1",
        "input_semantic": initial["input_semantic"],
        "cost_mode": cost_mode,
        "parameter_names": list(parameter_names),
        "process": {
            "drift": drift.value, "sigma": sigma.value, "discount_rate": rate.value,
            "initial_log_margin": x.value, "reset_log_gap": a.value,
            "refractory_delay": tau.value, "boundary_for_display": initial["boundary"],
            "beta": beta.value, "generator": "fixed Brownian half-line in log distance",
            "activity_law": "same generator after every deterministic-delay reset",
            "initial_state": "active, strictly positive gap",
            "reset_coordinate": "independent log gap; physical reset=b(theta)*exp(a)",
        },
        "financial_domain": {
            "formal_parameter_validation": True,
            "boundary_cash": initial["boundary_cash"],
            "failed_necessary_checks": failed_conditions,
            "optimal_admissibility": "failed_necessary_check" if failed_conditions else "not_certified",
            "applied_cost_sign": "nonnegative_payment" if cost.value >= 0 else "negative_payment_subsidy",
            "positive_root_is_not_admissibility": True,
        },
        "price_numerics": {
            "initial_region": initial["region"], "reset_region": reset["region"],
            "initial_entry": initial.get("numerical_entry", "explicit_margin_float64"),
            "actual_log_margin_96digits": initial.get("margin_96digits"),
            "free_boundary_precision": ("96-digit forward b/db, converted together to binary64"
                                        if physical_value is not None
                                        else "frozen v3 binary64 b/db at explicit-x entry"),
            "physical_margin_evaluation": "b*expm1(x), with complete b/x chain; no rounded V-b subtraction",
        },
        "outputs": {name: _serialize_scalar(item, parameter_names, tangent)
                    for name, item in scalars.items()},
        "risk_interpretation": "discounted expected lower-hit count, not a probability or put",
        "gradient_scope": "total family derivatives; HX reward and boundary vary with financial parameters",
        "boundary_message_scope": "at fixed financial parameters b is independent of initial input; use margin/activity to retain input dependence",
    }
    if times is not None:
        observations = np.asarray(times, dtype=float)
        activity = renewal_evaluate(Model(drift.value, sigma.value, x.value, a.value, tau.value),
                                    observations)
        # Existing five physical derivatives chained into this exact HX process.
        coordinate_jacobian = np.stack((drift.gradient, sigma.gradient, x.gradient,
                                        a.gradient, tau.gradient))
        output["activity"] = {
            "times": observations.tolist(),
            "generations_evaluated": activity["generations_evaluated"],
            **{name: _serialize_activity(activity[name],
                                         activity[name + "_gradient"] @ coordinate_jacobian,
                                         parameter_names, tangent)
               for name in ("density", "count")},
        }
    return output
