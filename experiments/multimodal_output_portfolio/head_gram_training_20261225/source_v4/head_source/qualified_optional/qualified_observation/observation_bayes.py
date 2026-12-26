"""Exact represented joint masses, visible histories and complete Bayes VJP."""
from dataclasses import dataclass
from fractions import Fraction
import math
import numpy as np
from observation_contracts import TARGET_IDS, digest, frozen
from observation_dependencies import joint

BAYES_PROFILE = "hepta.observation400.joint-bayes.v1"


@dataclass(frozen=True)
class ObservationTape:
    owner: object
    request_id: str
    parent_digest: str
    laws: tuple
    prior: np.ndarray
    channel_plus: np.ndarray
    probabilities: np.ndarray
    posteriors: tuple
    profile: str = BAYES_PROFILE


@dataclass(frozen=True)
class VisibleObservation:
    tape: ObservationTape
    row: int
    event: int


def bind(owner, request_id, parent_state, prior, channel_plus):
    if not isinstance(request_id, str) or not request_id or len(request_id) > 64:
        raise ValueError("A bounded explicit request identity is required")
    parent_state.validate()
    n = len(parent_state.boundary)
    beta = frozen(prior, (n, 3), "prior probabilities", 1.)
    channel = frozen(channel_plus, (n, 3), "channel probabilities", 1.)
    if np.any(beta <= 0) or np.any(np.abs(beta.sum(axis=1)-1) > 2e-14) or np.any(channel < 0):
        raise ValueError("Positive normalized prior and channel probabilities required")
    laws, probabilities = [], np.zeros((n, 2), dtype=np.float64)
    posteriors = [[None for _ in range(n)] for _ in range(2)]
    for row in range(n):
        weights = tuple(Fraction(float(x)) for x in beta[row])
        scale = sum(weights)
        weights = tuple(x/scale for x in weights)
        plus = tuple(Fraction(float(x)) for x in channel[row])
        law = joint.JointLaw(TARGET_IDS, tuple((b*(1-k), b*k) for b, k in zip(weights, plus)))
        laws.append(law)
        for event in (0, 1):
            probabilities[row, event] = float(law.marginal(event))
            posterior = law.posterior(event)
            if posterior is not None:
                posteriors[event][row] = tuple(float(x) for x in posterior)
    frozen_post = tuple(tuple(rows) for rows in posteriors)
    return ObservationTape(owner, request_id, digest("observation400.parent", (("state", parent_state.flat()),)),
                           tuple(laws), beta, channel, frozen(probabilities, (n, 2), "events", 1.), frozen_post)


def observed_posterior(tape, event, *, owner, request_id, parent_state, row):
    if (type(tape) is not ObservationTape or tape.profile != BAYES_PROFILE
            or tape.owner is not owner or tape.request_id != request_id
            or digest("observation400.parent", (("state", parent_state.flat()),)) != tape.parent_digest
            or type(row) is not int or not 0 <= row < len(tape.laws)
            or type(event) is not int or event not in (0, 1)):
        raise ValueError("Observation request, history, state or owner differs")
    if tape.laws[row].marginal(event) == 0:
        raise ValueError("An impossible event has no posterior or lawful continuation")
    return tape.posteriors[event][row]


def pullback(tape, event_bars, posterior_bars, *, owner):
    if type(tape) is not ObservationTape or tape.profile != BAYES_PROFILE or tape.owner is not owner:
        raise ValueError("The observation tape belongs to another graph")
    n = len(tape.laws)
    events = np.asarray(event_bars, dtype=np.float64)
    beliefs = np.asarray(posterior_bars, dtype=np.float64)
    if (events.shape != (n, 2) or beliefs.shape != (n, 2, 3)
            or not np.isfinite(events).all() or not np.isfinite(beliefs).all()):
        raise ValueError("Complete finite event and posterior cotangents required")
    prior_bar, channel_bar = np.zeros((n, 3)), np.zeros((n, 3))
    event_only, belief_only = np.zeros((n, 3)), np.zeros((n, 3))
    for row, law in enumerate(tape.laws):
        weights = tuple(sum(atoms) for atoms in law.masses)
        raw_prior = np.zeros(3)
        for event in (0, 1):
            mass = law.marginal(event)
            if not mass:
                if events[row, event] != 0 or np.any(beliefs[row, event] != 0):
                    raise ValueError("No cotangent may create an impossible event")
                continue
            posterior = law.posterior(event)
            center = math.fsum(float(posterior[y])*beliefs[row, event, y] for y in range(3))
            sign = 1. if event else -1.
            for y in range(3):
                bayes = (beliefs[row, event, y]-center)/float(mass)
                bar = events[row, event]+bayes
                k = tape.channel_plus[row, y] if event else 1-tape.channel_plus[row, y]
                raw_prior[y] += k*bar
                event_only[row, y] += sign*float(weights[y])*events[row, event]
                belief_only[row, y] += sign*float(weights[y])*bayes
        # Includes exact represented prior normalization; simplex/softmax follows outside.
        center = math.fsum(float(weights[y])*raw_prior[y] for y in range(3))
        prior_bar[row] = (raw_prior-center)/math.fsum(float(x) for x in tape.prior[row])
        channel_bar[row] = event_only[row]+belief_only[row]
    if not all(np.isfinite(x).all() for x in (prior_bar, channel_bar, event_only, belief_only)):
        raise FloatingPointError("Unrepresentable Bayes cotangent")
    return prior_bar, channel_bar, {"channel_event": event_only, "channel_belief": belief_only}
