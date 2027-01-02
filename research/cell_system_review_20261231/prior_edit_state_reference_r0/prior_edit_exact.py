"""Finite exact prior-only editing reference, without a business owner."""
from dataclasses import dataclass
from fractions import Fraction as F

MAX_ATOMS = 8
MAX_HISTORY = 8


@dataclass(frozen=True)
class Model:
    atoms: tuple  # (emission correctness, hidden-switch probability)
    weights: tuple

    def validate(self):
        if (type(self.atoms) is not tuple or type(self.weights) is not tuple
                or not 1 <= len(self.atoms) <= MAX_ATOMS
                or len(self.atoms) != len(self.weights)):
            raise ValueError("bounded immutable model required")
        for atom in self.atoms:
            if (type(atom) is not tuple or len(atom) != 2
                    or any(type(v) is not F or not 0 <= v <= 1 for v in atom)):
                raise ValueError("exact probability atoms required")
        if (any(type(w) is not F or w < 0 for w in self.weights)
                or sum(self.weights) != 1):
            raise ValueError("normalized nonnegative exact prior required")


@dataclass(frozen=True)
class State:
    model: Model
    cursor: int
    joint: tuple  # for each atom: (posterior minus, posterior plus)
    evidence: F

    def validate(self):
        self.model.validate()
        if (type(self.cursor) is not int or not 0 <= self.cursor <= MAX_HISTORY
                or type(self.evidence) is not F or not 0 < self.evidence <= 1
                or type(self.joint) is not tuple
                or len(self.joint) != len(self.model.atoms)):
            raise ValueError("bounded exact posterior required")
        for weight, pair in zip(self.model.weights, self.joint):
            if (type(pair) is not tuple or len(pair) != 2
                    or any(type(v) is not F or v < 0 for v in pair)
                    or (weight == 0 and pair != (F(), F()))):
                raise ValueError("joint support or scalar type mismatch")
        if sum(sum(pair) for pair in self.joint) != 1:
            raise ValueError("joint normalization required")


def seed(model):
    model.validate()
    state = State(model, 0, tuple((w / 2, w / 2) for w in model.weights), F(1))
    state.validate()
    return state


def advance(state, observation):
    state.validate()
    if type(observation) is not int or observation not in (-1, 1):
        raise ValueError("exact sign observation required")
    if state.cursor == MAX_HISTORY:
        raise ValueError("reference horizon exhausted")
    raw = []
    for (p, h), (minus, plus) in zip(state.model.atoms, state.joint):
        if state.cursor:
            minus, plus = minus * (1 - h) + plus * h, plus * (1 - h) + minus * h
        raw.append((minus * (p if observation == -1 else 1 - p),
                    plus * (p if observation == 1 else 1 - p)))
    likelihood = sum(sum(pair) for pair in raw)
    if likelihood <= 0:
        raise ValueError("observation has zero model evidence")
    result = State(state.model, state.cursor + 1,
                   tuple((minus / likelihood, plus / likelihood) for minus, plus in raw),
                   state.evidence * likelihood)
    result.validate()
    return result


def replay(model, history):
    if type(history) is not tuple or len(history) > MAX_HISTORY:
        raise ValueError("bounded immutable history required")
    state = seed(model)
    for observation in history:
        state = advance(state, observation)
    return state


def replace_prior(state, candidate):
    """Exact prior edit; no reset, history consumption, or owner generation."""
    state.validate()
    candidate.validate()
    if candidate.atoms != state.model.atoms:
        raise ValueError("dynamics or coordinate edit requires a different migration")
    raw = []
    for old, new, pair in zip(state.model.weights, candidate.weights, state.joint):
        if old == 0:
            if new:
                raise ValueError("new support has no recoverable likelihood")
            raw.append((F(), F()))
        else:
            ratio = new / old
            raw.append((ratio * pair[0], ratio * pair[1]))
    normalization = sum(sum(pair) for pair in raw)
    if normalization <= 0:
        raise ValueError("candidate has zero evidence on retained observations")
    result = State(candidate, state.cursor,
                   tuple((minus / normalization, plus / normalization) for minus, plus in raw),
                   state.evidence * normalization)
    result.validate()
    return result


def summaries(state):
    state.validate()
    plus = sum(pair[1] for pair in state.joint)
    forecast = F()
    for (p, h), (minus, plus_i) in zip(state.model.atoms, state.joint):
        if state.cursor:
            minus, plus_i = minus * (1 - h) + plus_i * h, plus_i * (1 - h) + minus * h
        forecast += p * plus_i + (1 - p) * minus
    return {"posterior_plus": plus, "forecast_plus": forecast, "evidence": state.evidence}


def saved(state):
    state.validate()
    return {"cursor": state.cursor, "atoms": state.model.atoms,
            "weights": state.model.weights, "joint": state.joint,
            "evidence": state.evidence, "summaries": summaries(state)}
