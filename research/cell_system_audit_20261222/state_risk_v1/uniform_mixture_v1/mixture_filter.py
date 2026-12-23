"""Exact bounded mixture over declared noise and event-law hypotheses.

Only current measured words and the current visible payload enter update.
The evaluator's family, nuisance, true event and future observations are absent.
"""
from dataclasses import dataclass, replace
from fractions import Fraction as F

from uniform_filter_v1.quantized_filter import (
    Belief, Piece, UniformModel, ZERO, breakpoints, declared_shift_model, emission_polynomial,
    initial_belief, integral, multiply, scale, update,
)


@dataclass(frozen=True)
class Hypothesis:
    name: str
    noise_mode: str
    event_law: str
    model: UniformModel

    def __post_init__(self):
        if self.noise_mode not in ('shared', 'iid') or self.event_law not in ('mixed', 'hold_suffix'):
            raise ValueError('declared nuisance and event laws required')
        if not isinstance(self.model, UniformModel):
            raise ValueError('validated uniform model required')


@dataclass(frozen=True)
class MixtureBelief:
    hypotheses: tuple
    probability: tuple
    beliefs: tuple
    steps: int


def initial_mixture(hypotheses, probabilities):
    if not 1 <= len(hypotheses) <= 8 or len(hypotheses) != len(probabilities):
        raise ValueError('one to eight explicit hypotheses and matching priors')
    if any(not isinstance(p, F) or p < 0 for p in probabilities) or sum(probabilities) != 1:
        raise ValueError('exact probability simplex required')
    if len({h.name for h in hypotheses}) != len(hypotheses):
        raise ValueError('unique hypothesis identities required')
    widths = {len(h.model.direction) for h in hypotheses}
    quantums = {h.model.quantum for h in hypotheses}
    if len(widths) != 1 or len(quantums) != 1:
        raise ValueError('hypotheses must describe the same measured variables')
    return MixtureBelief(tuple(hypotheses), tuple(probabilities),
                         tuple(initial_belief(h.model) for h in hypotheses), 0)


def marginal_moments(belief):
    values = tuple(sum((integral(p.channels[k], p.lower, p.upper) for p in belief.pieces), F(0)) for k in range(1, 7))
    return values[:3], values[3:]


def fresh_iid_nuisance(belief):
    moments = marginal_moments(belief)
    a = belief.model.nuisance_half_width
    density = F(1) / (2 * a)
    channels = ((density,),) + tuple((density * v,) for row in moments for v in row)
    return Belief(belief.model, (Piece(-a, a, channels),), belief.steps)


def condition_hold_suffix(belief, observation, payload):
    # The hypothesis, not an observed label, sets the event after its first step.
    model = belief.model
    if belief.steps >= model.max_steps:
        raise ValueError('reference step budget exhausted')
    if len(observation) != len(model.direction) or any(type(v) is not int or not -(1 << 31) <= v < (1 << 31) for v in observation):
        raise ValueError('bounded signed measurement words required')
    if not isinstance(payload, F) or not -1 <= payload <= 1:
        raise ValueError('visible payload must be an exact rational in [-1,1]')
    boundaries = breakpoints(model, observation)
    pieces = []
    for prior in belief.pieces:
        cuts = [prior.lower] + [v for v in boundaries if prior.lower < v < prior.upper] + [prior.upper]
        for lower, upper in zip(cuts, cuts[1:]):
            likelihood = emission_polynomial(model, observation, 0, lower, upper)
            channels = tuple(multiply(c, likelihood) for c in prior.channels)
            if channels[0] != ZERO:
                pieces.append(Piece(lower, upper, channels))
    if len(pieces) > model.max_pieces:
        raise ValueError('reference piece budget exhausted')
    evidence = sum((integral(p.channels[0], p.lower, p.upper) for p in pieces), F(0))
    if evidence <= 0:
        raise ValueError('observation has zero probability under this declared model')
    posterior = Belief(model, tuple(Piece(p.lower, p.upper, tuple(scale(c, 1 / evidence) for c in p.channels)) for p in pieces), belief.steps + 1)
    return posterior, {'evidence': evidence, 'event_probability': (F(1), F(0), F(0)),
                       'moments': marginal_moments(posterior)}


def mixture_update(prior, observation, payload):
    posteriors, reports, mass = [], [], []
    for hypothesis, weight, belief in zip(prior.hypotheses, prior.probability, prior.beliefs):
        if not weight:
            posteriors.append(belief)
            reports.append(None)
            mass.append(F(0))
            continue
        if belief.steps != prior.steps:
            raise ValueError('positive component has inconsistent time')
        current = fresh_iid_nuisance(belief) if hypothesis.noise_mode == 'iid' else belief
        try:
            if hypothesis.event_law == 'hold_suffix' and prior.steps:
                posterior, report = condition_hold_suffix(current, observation, payload)
            else:
                posterior, report = update(current, observation, payload)
        except ValueError as error:
            if str(error) != 'observation has zero probability under this declared model':
                raise
            posterior, report = belief, None
        posteriors.append(posterior)
        reports.append(report)
        mass.append(weight * report['evidence'] if report is not None else F(0))
    evidence = sum(mass)
    if evidence <= 0:
        raise ValueError('observation outside every declared hypothesis')
    weights = tuple(p / evidence for p in mass)
    moments = tuple(tuple(sum((w * r['moments'][slot][k] for w, r in zip(weights, reports) if w), F(0)) for k in range(3)) for slot in range(2))
    event = tuple(sum((w * r['event_probability'][e] for w, r in zip(weights, reports) if w), F(0)) for e in range(3))
    posterior = MixtureBelief(prior.hypotheses, weights, tuple(posteriors), prior.steps + 1)
    return posterior, {'evidence': evidence, 'profile_probability': weights,
                       'event_probability': event, 'moments': moments,
                       'positive_components': sum(w > 0 for w in weights),
                       'total_pieces': sum(len(b.pieces) for w, b in zip(weights, posteriors) if w),
                       'maximum_degree': max(len(c) - 1 for w, b in zip(weights, posteriors) if w for p in b.pieces for c in p.channels)}


def declared_hypotheses(quantum=1 << 24, max_steps=8):
    base = declared_shift_model(quantum=quantum, max_steps=max_steps)
    profiles = []
    for regime, a, b in [('normal', F(1, 2), F(1, 2)), ('shift', F(1), F(3, 4))]:
        for noise in ('iid', 'shared'):
            for event in ('mixed', 'hold_suffix'):
                model = replace(base, nuisance_half_width=a, sensor_half_width=b)
                profiles.append(Hypothesis(regime + '_' + noise + '_' + event, noise, event, model))
    return tuple(profiles)
