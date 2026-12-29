"""Fused Bayes credit, complete terminal credit, and stable simplex pullbacks."""
from dataclasses import dataclass
import math
from frozen_driver import driver
from joint_forward import Evaluation, PROFILE
from joint_numerics import ETA, divide, exp_difference, product, rational, real, total, word


@dataclass(frozen=True)
class Cotangents:
    evaluation: Evaluation
    event: tuple
    belief: tuple
    output_logits: tuple
    rewards: tuple
    future_fees: tuple
    preference_features: tuple
    current_fee: float
    child_values: tuple

    def joint_table(self):
        return tuple(tuple(None if self.event[e] is None else total((self.event[e], self.belief[y][e]))
                           for e in range(2)) for y in range(len(self.belief)))


def belief_centers(tape):
    reward, beta, pi = tape.terminal.rewards, tape.belief, tape.output_probability
    return tuple(-divide(total(product(word(beta[z]), total(
        product(word(pi[a]), exp_difference(reward[y][a], reward[z][a]))
        for a in range(len(pi)))) for z in range(len(beta))), ETA*tape.moment)
        for y in range(len(beta)))


def output_derivative(tape):
    reward, beta, pi = tape.terminal.rewards, tape.belief, tape.output_probability
    return tuple(divide(product(word(pi[a]), total(product(word(pi[b]), total(
        product(word(beta[y]), exp_difference(reward[y][b], reward[y][a]))
        for y in range(len(beta)))) for b in range(len(pi)))), ETA*tape.moment)
        for a in range(len(pi)))


def pullback(evaluation, value_bar=1.0):
    if type(evaluation) is not Evaluation or evaluation.profile != PROFILE:
        raise ValueError('The exact qualified evaluation tape is required')
    bar = real(value_bar, 'upstream value cotangent')
    law, step, coefficient = evaluation.law, evaluation.step, evaluation.coefficients
    p, q = word(law.marginal(1)), word(law.marginal(0))
    if p == 0 or q == 0:
        factors = tuple(None if t is None else 1/step.denominator for t in evaluation.terminals)
        event = tuple(None if t is None else 0.0 for t in evaluation.terminals)
    else:
        delta = evaluation.terminals[1].value-evaluation.terminals[0].value
        tanhc = math.tanh(step.z)/step.z if step.z != 0 else 1.0
        sech2 = 4*driver()._sigmoid_derivative(2*step.z)
        correction = 2*coefficient.amplitude*delta*tanhc*sech2
        factors = ((1+p*correction)/step.denominator, (1-q*correction)/step.denominator)
        event = (0.0, product(bar, step.probability_derivative))
    belief = [[None, None] for _ in law.target_ids]
    logits, rewards, fees, child_bars = [], [], [], []
    for e, tape in enumerate(evaluation.terminals):
        if tape is None:
            logits.append(None); rewards.append(None); fees.append(None); child_bars.append(None)
            continue
        factor = product(bar, factors[e])
        credit = product(bar, step.child_derivatives[e])
        for y, center in enumerate(belief_centers(tape)):
            belief[y][e] = product(factor, center)
        logits.append(tuple(product(credit, v) for v in output_derivative(tape)))
        rewards.append(tuple(tuple(divide(product(factor, word(law.masses[y][e]),
            word(tape.output_probability[a]), tape.exponential[y][a]), tape.moment)
            for a in range(len(tape.output_probability))) for y in range(len(law.target_ids))))
        fees.append(-credit)
        child_bars.append(credit)
    features = tuple(product(bar, v) for v in step.feature_derivatives)
    return Cotangents(evaluation, event, tuple(tuple(row) for row in belief), tuple(logits),
                     tuple(rewards), tuple(fees), features, -bar, tuple(child_bars))


def bound(evaluation, cotangent):
    if (type(evaluation) is not Evaluation or type(cotangent) is not Cotangents
            or cotangent.evaluation is not evaluation):
        raise ValueError('The cotangent must belong to this exact evaluation object')


def mass_tangent(evaluation, cotangent, direction):
    """Fixed-support, normalized joint-mass direction; no ghost-event derivative."""
    bound(evaluation, cotangent)
    law = evaluation.law
    if (not isinstance(direction, tuple) or len(direction) != len(law.target_ids)
            or any(not isinstance(row, tuple) or len(row) != 2 for row in direction)):
        raise ValueError('A complete joint-mass tangent layout is required')
    d = tuple(tuple(rational(v, 'joint tangent') for v in row) for row in direction)
    if sum(v for row in d for v in row) != 0:
        raise ValueError('The exact joint-mass tangent must sum to zero')
    if any(v != 0 and law.masses[y][e] == 0 for y, row in enumerate(d) for e, v in enumerate(row)):
        raise ValueError('A fixed-support tangent cannot create a missing joint atom')
    terms = []
    for e, event_bar in enumerate(cotangent.event):
        if event_bar is not None:
            terms.append(product(event_bar, word(sum(row[e] for row in d))))
            terms.extend(product(cotangent.belief[y][e], word(d[y][e])) for y in range(len(d)))
    return total(terms)


def softmax_pullback(evaluation, cotangent):
    """Centered contrasts keep a rare event beside a rounded dominant mass."""
    bound(evaluation, cotangent)
    law = evaluation.law
    if law.mode != 'softmax':
        raise ValueError('This evaluation has no joint-logit parameterization')
    active = [(y, e) for y in range(len(law.target_ids)) for e in range(2) if law.mask[y][e]]
    result = [[0.0, 0.0] for _ in law.target_ids]
    for y, e in active:
        # Keep event and Bayes paths separate until after their common offsets cancel.
        centered = total(product(word(law.masses[z][f]), total((
            cotangent.event[e]-cotangent.event[f],
            cotangent.belief[y][e]-cotangent.belief[z][f]))) for z, f in active)
        result[y][e] = product(word(law.masses[y][e]), centered)
    return tuple(tuple(row) for row in result)
