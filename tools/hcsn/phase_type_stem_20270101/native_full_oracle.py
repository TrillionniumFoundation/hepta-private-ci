"""Independent matrix oracle and explicit host transcription; no HIA imports."""

import math
import struct

import numpy as np
from scipy.linalg import expm


def parameters(words):
    actual = [struct.unpack("<f", struct.pack("<I", value))[0] for value in words]
    return actual[0], np.array(actual[1:], dtype=np.float64).reshape(2, 2, 4)


def matrix_propagate(prior, rate, micros):
    a = rate * micros / 1_000_000
    if a > 80:
        bound = .5 * math.exp(-a) + .25 * math.exp(-2 * a)
        return np.full(4, .25), {"method": "analytic_uniform_limit", "entry_error_bound": bound}
    generator = np.zeros((4, 4))
    for phase in range(4):
        generator[phase, phase] = -1
        generator[(phase + 1) % 4, phase] = 1
    return expm(a * generator) @ np.asarray(prior), {"method": "scipy_expm", "a": a}


def matrix_step(prior, words, codes, elapsed, horizon):
    rate, emission = parameters(words)
    state, first = matrix_propagate(prior, rate, elapsed)
    for sensor, code in enumerate(codes):
        if code != 1:
            state = state * emission[sensor, code // 2]
    evidence = float(state.sum())
    posterior = state / evidence
    forecast, second = matrix_propagate(posterior, rate, horizon)
    return tuple(posterior), evidence, tuple(forecast), [first, second]


def left_sum(values):
    # CPython 3.12+ built-in sum can use improved summation, unlike Rust's fold.
    total = 0.0
    for value in values:
        total = total + value
    return total


def host_normalize(values):
    mass = left_sum(values)
    return [value / mass for value in values]


def host_convolve(left, right):
    return host_normalize([left_sum(left[i] * right[(k - i) % 4] for i in range(4))
                           for k in range(4)])


def host_propagate(prior, rate, micros):
    """Operation-order transcription of Rust, not execution of its binary."""
    if micros == 0:
        return list(prior)
    a = rate * float(micros) / 1_000_000.0
    if a >= 40:
        return [.25] * 4
    squares = 0
    while a > .5:
        a *= .5
        squares += 1
    weights, term = [1.0, 0.0, 0.0, 0.0], 1.0
    for n in range(1, 33):
        term *= a / float(n)
        weights[n % 4] += term
    weights = host_normalize(weights)
    for _ in range(squares):
        weights = host_convolve(weights, weights)
    return host_convolve(prior, weights)


def host_step(prior, words, codes, elapsed, horizon):
    rate, emission = parameters(words)
    state = host_propagate(prior, rate, elapsed)
    for sensor, code in enumerate(codes):
        if code != 1:
            state = [value * float(emission[sensor, code // 2, phase])
                     for phase, value in enumerate(state)]
    evidence = left_sum(state)
    posterior = host_normalize(state)
    forecast = host_propagate(posterior, rate, horizon)
    return tuple(posterior), evidence, tuple(forecast)
