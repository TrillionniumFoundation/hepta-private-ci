"""One visible feedback step with the unknown target integrated at its children."""
from dataclasses import dataclass
import math
from frozen_driver import driver
from joint_numerics import ETA, normalized_exp, product, real, total, word
from joint_types import ConditionalTerminal, EVENTS, JointLaw

PROFILE = 'hepta.finite-joint-bayes-weighted-cubic.v1'


@dataclass(frozen=True)
class TerminalTape:
    terminal: ConditionalTerminal
    belief: tuple
    output_probability: tuple
    exponential: tuple
    moment: float
    value: float


@dataclass(frozen=True)
class Evaluation:
    law: JointLaw
    terminals: tuple
    features: tuple
    current_fee: float
    coefficients: object
    step: object
    value: float
    profile: str = PROFILE


def terminal_tape(terminal, belief):
    probability = normalized_exp(terminal.logits)
    exponential = tuple(tuple(math.exp(-ETA*r) for r in row) for row in terminal.rewards)
    peak_reward = max(r for y, row in enumerate(terminal.rewards) if belief[y] > 0 for r in row)
    delta = total(product(word(belief[y]), word(probability[a]),
                          math.expm1(ETA*(peak_reward-terminal.rewards[y][a])))
                  for y in range(len(belief)) for a in range(len(probability)))
    moment = product(math.exp(-ETA*peak_reward), 1+delta)
    if not math.isfinite(moment) or moment <= 0 or delta < 0:
        raise FloatingPointError('The conditional terminal moment is not representable')
    value = peak_reward-math.log1p(delta)/ETA-terminal.future_fee
    return TerminalTape(terminal, belief, probability, exponential, moment, value)


def evaluate(law, children, preference_features, current_fee=0.0):
    if type(law) is not JointLaw or not isinstance(children, tuple) or len(children) != 2:
        raise ValueError('An immutable complete joint law and two labelled children are required')
    if not isinstance(preference_features, tuple) or len(preference_features) != 8:
        raise ValueError('Eight current visible preference features are required')
    features = tuple(real(x, 'preference feature') for x in preference_features)
    fee = real(current_fee, 'current deterministic fee')
    if any(abs(x) > 2 for x in features) or not 0 <= fee <= .1:
        raise ValueError('The registered feature or current-fee domain was exceeded')
    # Check ALL event/target/absence contracts before evaluating any terminal.
    for e, child in enumerate(children):
        if law.marginal(e) == 0:
            if child is not None:
                raise ValueError('An impossible visible event must have child=None')
        elif (type(child) is not ConditionalTerminal or child.event_id != EVENTS[e]
              or child.target_ids != law.target_ids):
            raise ValueError('A positive event needs its correctly labelled complete target child')
    tapes = tuple(None if child is None else terminal_tape(child, law.posterior(e))
                  for e, child in enumerate(children))
    upstream = driver()
    coefficients = upstream.coefficients_from_features(features)
    step = upstream.implicit_bernoulli(tuple(None if t is None else t.value for t in tapes),
        law.marginal(1), coefficients, upstream.ContinuationBox(-.35, 1.0))
    value = upstream.subtract_current_fee(step, fee)
    return Evaluation(law, tapes, features, fee, coefficients, step, value)
