"""Pullbacks for the actual shared actor under the declared entropic profile.

Unlike recursive_node's nodewise optimum, these functions evaluate the supplied
actor. Physical action probabilities and risk-credit weights remain distinct.
All menus, event supports, eta, temperature and initial-context law are fixed
for each differentiation. This module supplies numerical research primitives.
"""

from dataclasses import dataclass
import math

import numpy as np

from risk_kernel import _positive, _probability, _vector, entropic_backup


def _credit_product(left, right):
    """Refuse nonzero derivative products lost to the floating-point range."""
    with np.errstate(over="ignore", under="ignore", invalid="ignore"):
        product = np.asarray(left) * np.asarray(right)
    if not np.all(np.isfinite(product)):
        raise FloatingPointError("composed derivative overflowed")
    if np.any((np.asarray(left) != 0) & (np.asarray(right) != 0) & (product == 0)):
        raise FloatingPointError("nonzero composed derivative underflowed")
    return product


@dataclass(frozen=True)
class PolicyBackup:
    value: float
    action_probabilities: np.ndarray
    action_cotangent: np.ndarray
    actor_logit_cotangent: np.ndarray
    prior_logit_cotangent: np.ndarray


def policy_backup(action_values, actor_logits, prior_logits, *, eta, temperature):
    """Evaluate CE_pi(Q - temperature * log(pi / prior)) and its full VJP.

    pi is the actual finite-support policy, not an independently optimized
    nodewise softmax. The actor-logit cotangent includes its sampling law and
    the derivative of the path cost. temperature=0 is an explicit unregularized
    profile; eta must remain strictly positive. No optimizer envelope is used.
    """
    values = _vector(action_values, "action values")
    actor_logits = _vector(actor_logits, "actor logits")
    prior_logits = _vector(prior_logits, "prior logits")
    _positive(eta, "eta")
    if not np.isfinite(temperature) or temperature < 0:
        raise ValueError("temperature must be finite and nonnegative")
    if values.shape != actor_logits.shape or values.shape != prior_logits.shape:
        raise ValueError("action values, actor and prior must share a legal menu")
    policy, log_policy = _probability(actor_logits)
    prior, log_prior = _probability(prior_logits)
    payoffs = values - temperature * (log_policy - log_prior)
    evaluated = entropic_backup(payoffs, actor_logits, eta)
    factor = 1.0 + eta * temperature
    if not math.isfinite(factor):
        raise FloatingPointError("actor-credit scale is not representable")
    # Reuse the centered small-eta law derivative instead of subtracting pi-w.
    actor_credit = _credit_product(factor, evaluated.logit_cotangent)
    prior_credit = _credit_product(temperature, evaluated.payoff_cotangent - prior)
    if not np.all(np.isfinite(actor_credit)) or not np.all(np.isfinite(prior_credit)):
        raise FloatingPointError("policy pullback is not representable")
    return PolicyBackup(evaluated.value, policy, evaluated.payoff_cotangent,
                        actor_credit, prior_credit)


@dataclass(frozen=True)
class RestrictedNode:
    value: float
    action_values: np.ndarray
    action_probabilities: np.ndarray
    action_credit: np.ndarray
    reward_cotangent: tuple
    continuation_cotangent: tuple
    discount_cotangent: tuple
    event_logit_cotangent: tuple
    actor_logit_cotangent: np.ndarray
    prior_logit_cotangent: np.ndarray


def restricted_node(rewards, continuations, discounts, event_logits,
                    actor_logits, prior_logits, *, eta, temperature):
    """Ragged finite-action backup, including the actual actor's sixth channel.

    A STOP action can have one terminal event while a refinement has several.
    Impossible events are omitted from the fixed menu, never padded by zeros.
    r is the net immediate payoff; callers must not subtract its costs twice.
    Continuation and discount inputs keep their original event-wise pairing.
    """
    groups = (rewards, continuations, discounts, event_logits)
    count = len(rewards)
    if count == 0 or any(len(group) != count for group in groups):
        raise ValueError("all event groups must share a nonempty action menu")
    rows = []
    conditional = []
    for a in range(count):
        row = tuple(_vector(group[a], "event row") for group in groups)
        if any(value.shape != row[0].shape for value in row):
            raise ValueError("each action must preserve the same event pairing")
        reward, continuation, discount, logits = row
        if np.any(discount < 0) or np.any(discount > 1):
            raise ValueError("discounts must lie in [0,1]")
        conditional.append(entropic_backup(reward + discount * continuation,
                                            logits, eta))
        rows.append(row)
    q = np.array([item.value for item in conditional])
    policy = policy_backup(q, actor_logits, prior_logits,
                           eta=eta, temperature=temperature)
    credit = tuple(_credit_product(policy.action_cotangent[a], item.payoff_cotangent)
                   for a, item in enumerate(conditional))
    law = tuple(_credit_product(policy.action_cotangent[a], item.logit_cotangent)
                for a, item in enumerate(conditional))
    return RestrictedNode(
        policy.value, q, policy.action_probabilities, policy.action_cotangent,
        credit,
        tuple(_credit_product(c, row[2]) for c, row in zip(credit, rows)),
        tuple(_credit_product(c, row[1]) for c, row in zip(credit, rows)),
        law, policy.actor_logit_cotangent, policy.prior_logit_cotangent,
    )


@dataclass(frozen=True)
class RootObjective:
    value: float
    context_probabilities: np.ndarray
    context_credit: np.ndarray
    mean_conditional_value: float

    def pullback(self, conditional_jacobian):
        """Combine shared-parameter conditional derivatives under fixed contexts."""
        jacobian = np.asarray(conditional_jacobian, dtype=np.float64)
        if jacobian.ndim != 2 or jacobian.shape[0] != self.context_credit.size:
            raise ValueError("one Jacobian row is required for every context")
        if not np.all(np.isfinite(jacobian)):
            raise ValueError("conditional Jacobian must be finite")
        weighted = _credit_product(self.context_credit[:, None], jacobian)
        try:
            result = np.array([math.fsum(weighted[:, index])
                               for index in range(jacobian.shape[1])])
        except OverflowError as exc:
            raise FloatingPointError("root pullback sum overflowed") from exc
        if not np.all(np.isfinite(result)):
            raise FloatingPointError("root pullback is not representable")
        return result


def root_objective(conditional_values, context_logits, *, eta):
    """Global initial CE for a fixed external context distribution.

    This is an explicitly chosen outer entropic aggregation. It does not flatten
    arbitrary discounted recursive trees into one terminal-return CE. Context
    weights are fixed evaluation data, not parameters the generator may change.
    The conditional mean is retained as a separate diagnostic, not as the loss.
    """
    values = _vector(conditional_values, "conditional values")
    evaluated = entropic_backup(values, context_logits, eta)
    scale = float(np.max(np.abs(values)))
    if scale == 0:
        mean = 0.0
    else:
        normalized = values / scale
        mean_scaled = math.fsum(evaluated.probabilities * normalized) / math.fsum(evaluated.probabilities)
        mean_scaled = min(float(np.max(normalized)), max(float(np.min(normalized)), mean_scaled))
        mean = scale * mean_scaled
    if not math.isfinite(mean):
        raise FloatingPointError("conditional diagnostic mean is not representable")
    return RootObjective(evaluated.value, evaluated.probabilities,
                         evaluated.payoff_cotangent, mean)
