"""Immutable, labelled finite joint laws and complete conditional terminals."""
from dataclasses import dataclass
from fractions import Fraction
from joint_numerics import MIN_MASS, normalized_exp, rational, real, word

EVENTS = ('minus', 'plus')


def identifiers(value, name, lower, upper):
    if (not isinstance(value, tuple) or not lower <= len(value) <= upper
            or any(type(v) is not str or not v or len(v) > 64 for v in value)
            or len(set(value)) != len(value)):
        raise ValueError(name+' must contain distinct finite identifiers')
    return value


def matrix(value, rows, columns, name):
    if (not isinstance(value, tuple) or len(value) != rows
            or any(not isinstance(row, tuple) or len(row) != columns for row in value)):
        raise ValueError(name+' has an invalid fixed layout')
    return value


def logits_masses(logits, mask, count):
    matrix(logits, count, 2, 'joint logits')
    matrix(mask, count, 2, 'fixed support mask')
    if any(type(x) is not bool for row in mask for x in row) or not any(x for row in mask for x in row):
        raise ValueError('A nonempty fixed boolean support mask is required')
    checked = tuple(tuple(real(x, 'joint logit') for x in row) for row in logits)
    if any(abs(x) > 600 for row in checked for x in row):
        raise ValueError('Joint logits exceed the declared finite range')
    active = [(y, e) for y in range(count) for e in range(2) if mask[y][e]]
    masses = normalized_exp(tuple(checked[y][e] for y, e in active))
    table = [[Fraction(0), Fraction(0)] for _ in range(count)]
    for (y, e), mass in zip(active, masses):
        table[y][e] = mass
    return tuple(tuple(row) for row in table)


@dataclass(frozen=True)
class JointLaw:
    target_ids: tuple
    masses: tuple
    mode: str = 'probabilities'
    logits: tuple | None = None
    mask: tuple | None = None

    def __post_init__(self):
        identifiers(self.target_ids, 'target support', 1, 8)
        matrix(self.masses, len(self.target_ids), 2, 'joint probabilities')
        masses = tuple(tuple(rational(x, 'joint probability') for x in row) for row in self.masses)
        if (any(x < 0 for row in masses for x in row)
                or sum(x for row in masses for x in row) != 1):
            raise ValueError('The complete exact joint probability table must sum to one')
        if any(0 < x < MIN_MASS for row in masses for x in row):
            raise ValueError('Positive joint masses must be at least 2**-900 in this profile')
        for row in masses:
            for mass in row:
                word(mass)
        if self.mode == 'probabilities':
            if self.logits is not None or self.mask is not None:
                raise ValueError('A fixed probability table has no softmax parameters')
        elif self.mode == 'softmax':
            if logits_masses(self.logits, self.mask, len(masses)) != masses:
                raise ValueError('Joint probability words are not bound to these logits and mask')
        else:
            raise ValueError('Unknown joint-law parameterization')
        object.__setattr__(self, 'masses', masses)

    def marginal(self, event):
        return sum(row[event] for row in self.masses)

    def posterior(self, event):
        mass = self.marginal(event)
        if not mass:
            return None
        return tuple(row[event]/mass for row in self.masses)


def from_logits(target_ids, logits, mask=None):
    identifiers(target_ids, 'target support', 1, 8)
    mask = tuple((True, True) for _ in target_ids) if mask is None else mask
    masses = logits_masses(logits, mask, len(target_ids))
    return JointLaw(target_ids, masses, 'softmax', logits, mask)


@dataclass(frozen=True)
class ConditionalTerminal:
    event_id: str
    target_ids: tuple
    output_ids: tuple
    logits: tuple
    rewards: tuple
    future_fee: float = 0.0

    def __post_init__(self):
        if self.event_id not in EVENTS:
            raise ValueError('A canonical visible event label is required')
        identifiers(self.target_ids, 'terminal target support', 1, 8)
        identifiers(self.output_ids, 'categorical output support', 2, 4)
        if not isinstance(self.logits, tuple) or len(self.logits) != len(self.output_ids):
            raise ValueError('Terminal output logits have the wrong layout')
        logits = tuple(real(x, 'output logit') for x in self.logits)
        if any(abs(x) > 4 for x in logits):
            raise ValueError('Output logits exceed the registered range [-4,4]')
        matrix(self.rewards, len(self.target_ids), len(logits), 'complete reward table')
        rewards = tuple(tuple(real(x, 'reward') for x in row) for row in self.rewards)
        if any(not 0 <= x <= 1 for row in rewards for x in row):
            raise ValueError('The complete target/output rewards must lie in [0,1]')
        fee = real(self.future_fee, 'future deterministic fee')
        if not 0 <= fee <= .1:
            raise ValueError('The child fee is outside [0,.1]')
        object.__setattr__(self, 'logits', logits)
        object.__setattr__(self, 'rewards', rewards)
        object.__setattr__(self, 'future_fee', fee)
