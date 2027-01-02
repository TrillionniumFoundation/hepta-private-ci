"""Exact finite frame metadata migration; no native bytes or live owner.

The existing State.evidence is cumulative Z. conditional is the semantic
counterpart of Gaussian offset 128, never that cumulative quantity.
"""
from dataclasses import asdict, dataclass
from fractions import Fraction as F
from hashlib import sha256
import json

from frozen.prior_edit_exact import Model, State, advance, replace_prior, seed, summaries

MAX_BITS = 2048
U64_MAX = (1 << 64) - 1


def bounded_fraction(value):
    if (type(value) is not F or value.numerator.bit_length() > MAX_BITS
            or value.denominator.bit_length() > MAX_BITS):
        raise ValueError("bounded exact scalar required")


def generation(value):
    if type(value) is not int or not 1 <= value <= U64_MAX:
        raise ValueError("explicit positive u64 generation required")


def canonical_digest(value):
    def rational(item):
        if type(item) is F:
            return [str(item.numerator), str(item.denominator)]
        raise TypeError(type(item).__name__)
    raw = json.dumps(asdict(value), default=rational, sort_keys=True,
                     separators=(",", ":"), allow_nan=False).encode()
    return sha256(raw).hexdigest()


@dataclass(frozen=True)
class Material:
    model: Model
    raw_prior: tuple

    def validate(self):
        if type(self.model) is not Model or type(self.raw_prior) is not tuple:
            raise ValueError("immutable original finite model required")
        if (type(self.model.atoms) is not tuple or type(self.model.weights) is not tuple
                or not 1 <= len(self.model.atoms) <= 8
                or len(self.model.atoms) != len(self.model.weights)
                or len(self.raw_prior) != len(self.model.weights)
                or any(type(pair) is not tuple or len(pair) != 2
                       for pair in self.model.atoms)):
            raise ValueError("full ordered bounded prior required")
        for value in self.raw_prior + self.model.weights:
            bounded_fraction(value)
        for pair in self.model.atoms:
            for value in pair:
                bounded_fraction(value)
        self.model.validate()
        if any(value < 0 for value in self.raw_prior):
            raise ValueError("nonnegative raw prior required")
        total = sum(self.raw_prior, F())
        bounded_fraction(total)
        if total <= 0 or tuple(value / total for value in self.raw_prior) != self.model.weights:
            raise ValueError("normalized model and raw prior disagree")

    def digest(self):
        self.validate()
        return canonical_digest(self)


@dataclass(frozen=True)
class ExactFrame:
    material: Material
    state: State
    history: tuple
    generation: int
    sequence: int
    conditional: F
    forecast_before: F
    prior_sum: F

    def validate(self):
        if type(self.material) is not Material:
            raise ValueError("complete finite material required")
        self.material.validate()
        if type(self.state) is not State or self.state.model != self.material.model:
            raise ValueError("full model and state must be one pair")
        if (type(self.state.joint) is not tuple
                or len(self.state.joint) != len(self.material.model.atoms)
                or any(type(pair) is not tuple or len(pair) != 2
                       for pair in self.state.joint)):
            raise ValueError("bounded complete joint required")
        for value in (self.state.evidence, self.conditional, self.forecast_before,
                      self.prior_sum, *(x for pair in self.state.joint for x in pair)):
            bounded_fraction(value)
        self.state.validate()
        generation(self.generation)
        if (type(self.history) is not tuple or len(self.history) != self.state.cursor
                or any(type(x) is not int or x not in (-1, 1) for x in self.history)
                or type(self.sequence) is not int or self.sequence != self.state.cursor):
            raise ValueError("original cursor, sequence and complete history required")
        if (not 0 < self.conditional <= 1 or not 0 <= self.forecast_before <= 1
                or self.prior_sum != sum(self.material.raw_prior, F())):
            raise ValueError("complete numeric metadata invalid")
        if not self.history:
            if (self.state != seed(self.material.model) or self.conditional != 1
                    or self.forecast_before != F(1, 2)):
                raise ValueError("genesis metadata is fixed")
        elif self.conditional != (self.forecast_before if self.history[-1] == 1
                                  else 1 - self.forecast_before):
            raise ValueError("observed factor and pre-observation forecast disagree")

    def digest(self):
        self.validate()
        return canonical_digest(self)


@dataclass(frozen=True)
class MigrationMath:
    before_digest: str
    prefix_digest: str | None
    after: ExactFrame
    current_ratio: F
    prefix_ratio: F


def posterior_ratio(state, candidate):
    # Uses full joint masses, never cumulative evidence or offset 128.
    return sum((new / old) * sum(pair)
               for old, new, pair in zip(state.model.weights, candidate.weights,
                                         state.joint, strict=True) if old > 0)


def migrate_metadata(before, candidate, candidate_generation, prefix):
    """Return a pure exact proposal. Caller values never grant owner authority.

    A nonseed call requires the original adjacent prefix. Only that one original
    edge is checked here; this is not authentication of its entire history.
    """
    if type(before) is not ExactFrame or type(candidate) is not Material:
        raise ValueError("complete typed finite inputs required")
    before.validate()
    candidate.validate()
    generation(candidate_generation)
    if candidate_generation <= before.generation:
        raise ValueError("explicit newer candidate generation claim required")
    if before.history:
        if type(prefix) is not ExactFrame:
            raise ValueError("original prefix witness required")
        prefix.validate()
        if (prefix.material != before.material or prefix.generation != before.generation
                or prefix.history != before.history[:-1]
                or advance(prefix.state, before.history[-1]) != before.state
                or before.conditional != before.state.evidence / prefix.state.evidence
                or before.forecast_before != summaries(prefix.state)["forecast_plus"]):
            raise ValueError("original prefix/current edge mismatch")
        new_prefix = replace_prior(prefix.state, candidate.model)
        prefix_ratio = posterior_ratio(prefix.state, candidate.model)
        if new_prefix.evidence != prefix.state.evidence * prefix_ratio:
            raise ValueError("reference cumulative evidence disagrees with prefix ratio")
        forecast = summaries(new_prefix)["forecast_plus"]
        prefix_digest = prefix.digest()
    else:
        if prefix is not None:
            raise ValueError("genesis has no prior observation witness")
        prefix_ratio, forecast, prefix_digest = F(1), F(1, 2), None
    new_state = replace_prior(before.state, candidate.model)
    current_ratio = posterior_ratio(before.state, candidate.model)
    if new_state.evidence != before.state.evidence * current_ratio:
        raise ValueError("reference cumulative evidence disagrees with current ratio")
    conditional = (before.conditional * current_ratio / prefix_ratio
                   if before.history else F(1))
    after = ExactFrame(candidate, new_state, before.history, candidate_generation,
                       before.sequence, conditional, forecast,
                       sum(candidate.raw_prior, F()))
    after.validate()
    return MigrationMath(before.digest(), prefix_digest, after,
                         current_ratio, prefix_ratio)


def undo_last_observation(state, observation):
    """Exact stochastic-law metadata from the current complete joint.

    The supplied sign must be the authentic last observation. No transition
    inverse or prefix state is used. This is not an inverse of rounded F64.
    """
    if type(state) is not State or type(observation) is not int or observation not in (-1, 1):
        raise ValueError("complete state and original observation required")
    if type(state.model) is not Model:
        raise ValueError("original finite model required")
    Material(state.model, state.model.weights).validate()
    bounded_fraction(state.evidence)
    if (type(state.joint) is not tuple or len(state.joint) > 8
            or any(type(pair) is not tuple or len(pair) != 2 for pair in state.joint)):
        raise ValueError("bounded joint required")
    for pair in state.joint:
        for value in pair:
            bounded_fraction(value)
    state.validate()
    if state.cursor == 0 or any(not 0 < p < 1 for p, _ in state.model.atoms):
        raise ValueError("nonseed and strictly positive likelihoods required")
    reciprocal, positive = F(), F()
    for (p, _), pair in zip(state.model.atoms, state.joint, strict=True):
        for sign, mass in zip((-1, 1), pair, strict=True):
            likelihood = p if sign == observation else 1 - p
            plus_likelihood = p if sign == 1 else 1 - p
            reciprocal += mass / likelihood
            positive += mass * plus_likelihood / likelihood
    bounded_fraction(reciprocal)
    bounded_fraction(positive)
    if reciprocal <= 0:
        raise ValueError("positive reciprocal likelihood required")
    return {"conditional": 1 / reciprocal, "forecast_before": positive / reciprocal}
