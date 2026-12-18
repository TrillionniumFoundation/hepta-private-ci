"""Stable normalized boundary response for one frozen degree6 field.

This sends an internal boundary-response feature, including at zero amplitude;
it does not claim that a physically constant boundary retains hidden state.
"""
from fractions import Fraction

import numpy as np

from liquidity_field import prepare_numpy


def prepare_response(table_path, expected_sha256):
    static = prepare_numpy(table_path, expected_sha256)
    if static["mid"] != .035:
        raise ValueError("this response profile requires ell0 equal to the table midpoint")
    basis = [[Fraction(1)], [Fraction(0), Fraction(1)]]
    for degree in range(2, 7):
        row = [Fraction(0)]*(degree+1)
        for i, value in enumerate(basis[-1]):
            row[i+1] += 2*value
        for i, value in enumerate(basis[-2]):
            row[i] -= value
        basis.append(row)
    power = [Fraction(0)]*7
    for coefficient, row in zip(static["matrix"][:, 0], basis):
        for i, value in enumerate(row):
            power[i] += Fraction(float(coefficient))*value
    exact = power[1:]
    floating = np.array(list(map(float, exact)), dtype=np.float64)
    errors = [abs(Fraction(float(v))-q) for v, q in zip(floating, exact)]
    half = Fraction(float(static["half"]))
    conversion_bounds = {
        "response_value": sum(errors)/half,
        "amplitude_derivative": sum(i*error for i, error in enumerate(errors))/(half*half),
        "state_derivative": sum((i+1)*error for i, error in enumerate(errors))/half}
    floating.setflags(write=False)
    return {"static": static, "quotient": floating, "exact_quotient": exact,
            "conversion_bounds": conversion_bounds, "half": float(half)}


def _coordinates(amplitude, state):
    values = [np.asarray(amplitude), np.asarray(state)]
    for value in values:
        if value.dtype not in (np.dtype("float64"), np.dtype("complex128")) or not value.size or not np.all(np.isfinite(value)):
            raise ValueError("nonempty finite binary64 response coordinates required")
    amplitude, state = np.broadcast_arrays(*values)
    if np.any(abs(amplitude.real) > .00049) or np.any(abs(state.real) > 2):
        raise ValueError("outside normalized response profile")
    return amplitude, state


def _horner(coefficients, value):
    result = np.zeros_like(value)+coefficients[-1]
    for coefficient in coefficients[-2::-1]:
        result = result*value+coefficient
    return result


def response(prepared, amplitude, state):
    amplitude, state = _coordinates(amplitude, state)
    tau = np.tanh(state)
    scaled = amplitude*tau/prepared["half"]
    return tau/prepared["half"]*_horner(prepared["quotient"], scaled)


def response_jacobian(prepared, amplitude, state):
    """Columns are amplitude and adaptation state, including amplitude zero."""
    amplitude, state = _coordinates(amplitude, state)
    half, coefficients = prepared["half"], prepared["quotient"]
    tau = np.tanh(state)
    scaled = amplitude*tau/half
    polynomial = _horner(coefficients, scaled)
    derivative = _horner(coefficients[1:]*np.arange(1, len(coefficients)), scaled)
    de = tau*tau/(half*half)*derivative
    dz = (1-tau*tau)/half*(polynomial+scaled*derivative)
    return np.stack((de, dz), -1)
