"""Exact bounded reference for quantized uniform observations and shared noise.

The continuous nuisance is retained as a piecewise polynomial density. Each
piece also carries six unnormalized target-memory moment densities. This
reference uses rational arithmetic and makes no production-speed claim.
"""
from dataclasses import dataclass
from fractions import Fraction as F

ZERO = (F(0),)


def trim(coefficients):
    output = list(coefficients)
    while len(output) > 1 and output[-1] == 0:
        output.pop()
    return tuple(output)


def add(*polynomials):
    output = [F(0)] * max(map(len, polynomials))
    for polynomial in polynomials:
        for index, coefficient in enumerate(polynomial):
            output[index] += coefficient
    return trim(output)


def scale(polynomial, factor):
    return trim(coefficient * factor for coefficient in polynomial)


def multiply(left, right):
    output = [F(0)] * (len(left) + len(right) - 1)
    for i, a in enumerate(left):
        for j, b in enumerate(right):
            output[i + j] += a * b
    return trim(output)


def integral(polynomial, lower, upper):
    return sum((coefficient * (upper ** (k + 1) - lower ** (k + 1)) / (k + 1)
                for k, coefficient in enumerate(polynomial)), F(0))


@dataclass(frozen=True)
class UniformModel:
    means: tuple
    direction: tuple
    nuisance_half_width: F
    sensor_half_width: F
    event_prior: tuple
    quantum: int = 1 << 24
    max_steps: int = 8
    max_pieces: int = 4096

    def __post_init__(self):
        width = len(self.direction)
        if not 1 <= width <= 4 or len(self.means) != 3:
            raise ValueError("three classes and one to four measured coordinates")
        if any(len(row) != width for row in self.means) or any(s not in (-1, 1) for s in self.direction):
            raise ValueError("mean dimensions and signed nuisance directions")
        numbers = [v for row in self.means for v in row]
        numbers += [self.nuisance_half_width, self.sensor_half_width, *self.event_prior]
        if any(not isinstance(v, F) for v in numbers):
            raise ValueError("exact rational model parameters required")
        if len(self.event_prior) != 3 or min(self.event_prior) <= 0 or sum(self.event_prior) != 1:
            raise ValueError("strictly positive event simplex")
        if min(self.nuisance_half_width, self.sensor_half_width) <= 0:
            raise ValueError("positive uniform support widths")
        if not isinstance(self.quantum, int) or self.quantum < 2:
            raise ValueError("positive integer measurement scale")
        if not 1 <= self.max_steps <= 8 or not 1 <= self.max_pieces <= 4096:
            raise ValueError("bounded reference resources")


@dataclass(frozen=True)
class Piece:
    lower: F
    upper: F
    channels: tuple


@dataclass(frozen=True)
class Belief:
    model: UniformModel
    pieces: tuple
    steps: int


def initial_belief(model):
    a = model.nuisance_half_width
    channels = ((1 / (2 * a),),) + (ZERO,) * 6
    return Belief(model, (Piece(-a, a, channels),), 0)


def probability_at(model, observation, event, nuisance):
    result = F(1)
    b = model.sensor_half_width
    for code, mean, direction in zip(observation, model.means[event], model.direction):
        center = mean + direction * nuisance
        lower = F(2 * code - 1, 2 * model.quantum) - center
        upper = F(2 * code + 1, 2 * model.quantum) - center
        overlap = max(F(0), min(b, upper) - max(-b, lower))
        result *= overlap / (2 * b)
    return result


def breakpoints(model, observation):
    boundaries = set()
    b = model.sensor_half_width
    for means in model.means:
        for code, mean, direction in zip(observation, means, model.direction):
            for edge in (F(2 * code - 1, 2 * model.quantum), F(2 * code + 1, 2 * model.quantum)):
                for sensor_edge in (-b, b):
                    boundaries.add((edge - mean - sensor_edge) / direction)
    return tuple(sorted(boundaries))


def emission_polynomial(model, observation, event, lower, upper):
    # Every coordinate overlap is affine between the complete breakpoints.
    left = (2 * lower + upper) / 3
    right = (lower + 2 * upper) / 3
    result = (F(1),)
    b = model.sensor_half_width
    for code, mean, direction in zip(observation, model.means[event], model.direction):
        values = []
        for nuisance in (left, right):
            center = mean + direction * nuisance
            lo = F(2 * code - 1, 2 * model.quantum) - center
            hi = F(2 * code + 1, 2 * model.quantum) - center
            values.append(max(F(0), min(b, hi) - max(-b, lo)) / (2 * b))
        slope = (values[1] - values[0]) / (right - left)
        result = multiply(result, (values[0] - slope * left, slope))
    return result


def update(belief, observation, payload):
    model = belief.model
    if belief.steps >= model.max_steps:
        raise ValueError("reference step budget exhausted")
    if len(observation) != len(model.direction) or any(type(v) is not int or not -(1 << 31) <= v < (1 << 31) for v in observation):
        raise ValueError("bounded signed measurement words required")
    if not isinstance(payload, F) or not -1 <= payload <= 1:
        raise ValueError("visible payload must be an exact rational in [-1,1]")
    boundaries = breakpoints(model, observation)
    pending, event_mass = [], [F(0)] * 3
    for piece in belief.pieces:
        cuts = [piece.lower] + [v for v in boundaries if piece.lower < v < piece.upper] + [piece.upper]
        f, vf, mf, sf, vl, ml, sl = piece.channels
        for lower, upper in zip(cuts, cuts[1:]):
            event_weight = [scale(emission_polynomial(model, observation, e, lower, upper), model.event_prior[e]) for e in range(3)]
            h, w, r = event_weight
            density = multiply(f, add(h, w, r))
            if density == ZERO:
                continue
            for event, weight in enumerate(event_weight):
                event_mass[event] += integral(multiply(f, weight), lower, upper)
            retain_first = add(h, w)
            empty_first_write = multiply(add(f, scale(vf, -1)), w)
            new_channels = (
                density,
                add(multiply(h, vf), multiply(w, f)),
                add(multiply(retain_first, mf), scale(empty_first_write, payload)),
                add(multiply(retain_first, sf), scale(empty_first_write, payload ** 2)),
                add(multiply(h, vl), multiply(w, f)),
                add(multiply(h, ml), scale(multiply(w, f), payload)),
                add(multiply(h, sl), scale(multiply(w, f), payload ** 2)),
            )
            pending.append(Piece(lower, upper, new_channels))
    if len(pending) > model.max_pieces:
        raise ValueError("reference piece budget exhausted")
    evidence = sum(event_mass)
    if evidence <= 0:
        raise ValueError("observation has zero probability under this declared model")
    pieces = tuple(Piece(p.lower, p.upper, tuple(scale(c, 1 / evidence) for c in p.channels)) for p in pending)
    result = Belief(model, pieces, belief.steps + 1)
    moments = tuple(sum((integral(p.channels[k], p.lower, p.upper) for p in pieces), F(0)) for k in range(1, 7))
    return result, {'evidence': evidence, 'event_probability': tuple(p / evidence for p in event_mass),
                    'moments': (moments[:3], moments[3:]), 'pieces': len(pieces),
                    'maximum_degree': max(len(c) - 1 for p in pieces for c in p.channels),
                    'coefficient_count': sum(len(c) for p in pieces for c in p.channels)}


def declared_shift_model(quantum=1 << 24, max_steps=8):
    # Declared generator constants, not parameters learned from the 1536-example T.
    return UniformModel(
        means=((F(-3, 4), F(-3, 4), F(0), F(-3, 4)),
               (F(3, 4), F(-3, 4), F(3, 4), F(0)),
               (F(-3, 4), F(3, 4), F(-3, 4), F(0))),
        direction=(1, 1, -1, -1), nuisance_half_width=F(1),
        sensor_half_width=F(3, 4), event_prior=(F(7, 10), F(1, 4), F(1, 20)),
        quantum=quantum, max_steps=max_steps)
