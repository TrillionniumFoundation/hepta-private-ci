"""Finite-support research derivatives for one declared entropic NDU profile.

This is a NumPy reference, not a learned world model, production dispatcher,
complete generator trainer, or proof of floating-point/population error bounds.
Logits describe the physical event law. Tilted weights transmit credit; they
must not silently replace that physical law during generation.
"""

from dataclasses import dataclass
import math

import numpy as np


def _vector(value, name):
    array = np.asarray(value, dtype=np.float64)
    if array.ndim != 1 or array.size == 0 or not np.all(np.isfinite(array)):
        raise ValueError(f"{name} must be a nonempty finite vector")
    return array


def _positive(value, name):
    if not np.isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be finite and positive")


def _probability(logits):
    shifted = logits - np.max(logits)
    if not np.all(np.isfinite(shifted)):
        raise FloatingPointError("logit span is not representable")
    exponentials = np.exp(shifted)
    total = math.fsum(exponentials)
    probabilities = exponentials / total
    if not np.all(probabilities > 0):
        raise FloatingPointError("positive event support underflowed")
    return probabilities, shifted - math.log(total)


@dataclass(frozen=True)
class EntropicBackup:
    value: float
    probabilities: np.ndarray
    payoff_cotangent: np.ndarray
    logit_cotangent: np.ndarray

    def directional(self, payoff_direction, logit_direction):
        """Total directional derivative; the two coordinates are distinct."""
        payoff = _vector(payoff_direction, "payoff direction")
        logits = _vector(logit_direction, "logit direction")
        if payoff.shape != self.probabilities.shape or logits.shape != payoff.shape:
            raise ValueError("direction shapes differ from event support")
        return float(self.payoff_cotangent @ payoff + self.logit_cotangent @ logits)


def entropic_backup(payoffs, event_logits, eta):
    """Return CE and exact-real-arithmetic derivatives in F and event logits.

    F may already contain reward + beta * continuation. The caller propagates
    both resulting cotangents through its actual network. eta is fixed; changes
    to eta, support, legal menus or event timing need their own derivatives.
    A centered expm1 branch prevents the small-eta law term from subtracting
    two near-identical probability vectors. No implicit eta=0 profile is used.
    """
    values = _vector(payoffs, "payoffs")
    logits = _vector(event_logits, "event logits")
    _positive(eta, "eta")
    if values.shape != logits.shape:
        raise ValueError("payoffs and logits must have identical support")
    probabilities, log_probabilities = _probability(logits)
    anchor = float(np.min(values))
    offsets = values - anchor
    scaled = eta * offsets
    if not np.all(np.isfinite(scaled)):
        raise FloatingPointError("risk-scaled payoff span is not representable")
    if np.any((offsets > 0) & (scaled == 0)):
        raise FloatingPointError("positive risk-scaled payoff underflowed")
    if float(np.max(scaled)) <= 0.5:
        changes = np.expm1(-scaled)
        weighted_changes = probabilities * changes
        if np.any((changes != 0) & (weighted_changes == 0)):
            raise FloatingPointError("nonzero weighted moment change underflowed")
        mean_change = math.fsum(weighted_changes)
        denominator = 1.0 + mean_change
        value = anchor - math.log1p(mean_change) / eta
        tilted = probabilities * (1.0 + changes) / denominator
        law = probabilities * ((mean_change - changes) / eta) / denominator
    else:
        log_terms = log_probabilities - scaled
        maximum = float(np.max(log_terms))
        centered = np.exp(log_terms - maximum)
        total = math.fsum(centered)
        value = anchor - (maximum + math.log(total)) / eta
        tilted = centered / total
        law = (probabilities - tilted) / eta
    if not np.isfinite(value) or not np.all(np.isfinite(law)):
        raise FloatingPointError("non-finite entropic result")
    if not np.all(tilted > 0):
        raise FloatingPointError("positive tilted support underflowed")
    return EntropicBackup(float(value), probabilities, tilted, law)


@dataclass(frozen=True)
class SoftPortfolio:
    value: float
    action_cotangent: np.ndarray
    prior_logit_cotangent: np.ndarray


def soft_portfolio(action_values, prior_logits, temperature):
    """Optimize the CE-internal path cost tau * log(pi / pi0).

    This formula does not optimize CE minus an external mean KL. It requires
    free nodewise action probabilities and conditional action values held fixed
    during that node optimization. A shared restricted actor needs its own loss.
    """
    values = _vector(action_values, "action values")
    logits = _vector(prior_logits, "prior logits")
    _positive(temperature, "temperature")
    if values.shape != logits.shape:
        raise ValueError("action values and prior logits must share a menu")
    prior, log_prior = _probability(logits)
    anchor = float(np.max(values))
    log_terms = log_prior + (values - anchor) / temperature
    if not np.all(np.isfinite(log_terms)):
        raise FloatingPointError("temperature-scaled action span is not representable")
    maximum = float(np.max(log_terms))
    terms = np.exp(log_terms - maximum)
    total = math.fsum(terms)
    policy = terms / total
    if not np.all(policy > 0):
        raise FloatingPointError("positive optimal action support underflowed")
    value = anchor + temperature * (maximum + math.log(total))
    prior_gradient = temperature * (policy - prior)
    if not np.isfinite(value) or not np.all(np.isfinite(prior_gradient)):
        raise FloatingPointError("non-finite soft-portfolio result")
    return SoftPortfolio(float(value), policy, prior_gradient)


@dataclass(frozen=True)
class RecursiveNode:
    value: float
    action_values: np.ndarray
    action_probabilities: np.ndarray
    reward_cotangent: np.ndarray
    continuation_cotangent: np.ndarray
    discount_cotangent: np.ndarray
    event_logit_cotangent: np.ndarray
    prior_logit_cotangent: np.ndarray


def recursive_node(rewards, continuations, discounts, event_logits, prior_logits,
                   *, eta, temperature):
    """Finite A x J backup, with separate VJPs for all five input coordinates.

    Different legal support sizes can be processed by composing the two scalar
    primitives instead. No zero-probability padding or missing-state zero fill is
    accepted. All nodes in a finite budget tree can recursively use this VJP.
    """
    arrays = [np.asarray(v, dtype=np.float64) for v in
              (rewards, continuations, discounts, event_logits)]
    shape = arrays[0].shape
    if len(shape) != 2 or 0 in shape or any(a.shape != shape for a in arrays):
        raise ValueError("event arrays must have one common nonempty A x J shape")
    if any(not np.all(np.isfinite(a)) for a in arrays):
        raise ValueError("event arrays must be finite")
    reward, continuation, discount, logits = arrays
    if np.any(discount < 0) or np.any(discount > 1):
        raise ValueError("this profile requires discounts in [0,1]")
    conditional = [entropic_backup(reward[a] + discount[a] * continuation[a],
                                   logits[a], eta) for a in range(shape[0])]
    q = np.array([result.value for result in conditional])
    portfolio = soft_portfolio(q, prior_logits, temperature)
    credit = portfolio.action_cotangent[:, None] * np.stack(
        [result.payoff_cotangent for result in conditional])
    law = portfolio.action_cotangent[:, None] * np.stack(
        [result.logit_cotangent for result in conditional])
    return RecursiveNode(portfolio.value, q, portfolio.action_cotangent,
                         credit, credit * discount, credit * continuation,
                         law, portfolio.prior_logit_cotangent)


def sharp_tv_radius(eta, payoff_width, total_variation):
    """Sharp range-only CE modulus; TV is assumed, never estimated here."""
    _positive(eta, "eta")
    if not np.isfinite(payoff_width) or payoff_width < 0:
        raise ValueError("payoff width must be finite and nonnegative")
    if not np.isfinite(total_variation) or not 0 <= total_variation <= 1:
        raise ValueError("total variation must lie in [0,1]")
    if total_variation == 0 or payoff_width == 0:
        return 0.0
    if total_variation == 1:
        return float(payoff_width)
    scaled = eta * payoff_width
    if not np.isfinite(scaled):
        raise FloatingPointError("risk-scaled range is not representable")
    if scaled == 0:
        raise FloatingPointError("positive risk-scaled range underflowed")
    if scaled <= 700:
        increment = total_variation * math.expm1(scaled)
        if increment == 0:
            raise FloatingPointError("positive TV moment increment underflowed")
        log_mixture = math.log1p(increment)
    else:
        log_increment = math.log(total_variation) + scaled + math.log1p(-math.exp(-scaled))
        log_mixture = float(np.logaddexp(0.0, log_increment))
    radius = log_mixture / eta
    if not np.isfinite(radius) or radius <= 0:
        raise FloatingPointError("positive TV radius is not representable")
    return radius
