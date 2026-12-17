"""O(M*d) cotangents for a fixed polynomial of a population mean.

The numerical forward is the distinct-index polynomial U-statistic.
No per-sample parameter-gradient matrix is constructed or accepted.
"""
import numpy as np


def _real_finite(value, name):
    array = np.asarray(value)
    if array.dtype.kind not in "iuf":
        raise TypeError(name + " must contain real numeric values")
    try:
        with np.errstate(over="raise", invalid="raise", under="raise"):
            array = array.astype(np.float64, copy=False)
    except FloatingPointError as error:
        raise ValueError(name + " cannot be represented in float64") from error
    if not np.isfinite(array).all():
        raise ValueError(name + " must be finite")
    return array


def polynomial_mean_cotangents(values, coefficients):
    """Return moments [d+1], scalar value, and weights d(value)/dY_i [M].

    Values are one conditional IID sample axis, not separate modalities.
    Require M>=max(1,d), counting trailing coefficient zeros in d.
    Coefficients are fixed; statistical assumptions belong to the caller.
    Time and tape memory are O(M*d), independent of model parameter count.
    """
    y = _real_finite(values, "values")
    c = _real_finite(coefficients, "coefficients")
    if y.ndim != 1 or not y.size:
        raise ValueError("values must have nonempty shape [M]")
    if c.ndim != 1 or not c.size:
        raise ValueError("coefficients must have nonempty shape [d+1]")
    samples, degree = y.size, c.size-1
    if samples < degree:
        raise ValueError("M must be at least the declared polynomial degree")
    tape = np.zeros((samples+1, degree+1), dtype=np.float64)
    tape[:, 0] = 1.
    weights = np.zeros(samples, dtype=np.float64)
    adjoint = c.copy()
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise", under="raise"):
            for n in range(1, samples+1):
                width = min(n, degree)
                take = np.arange(1, width+1, dtype=np.float64)/n
                tape[n, 1:width+1] = (
                    (1-take)*tape[n-1, 1:width+1] + take*y[n-1]*tape[n-1, :width])
            value = float(np.sum(c*tape[samples]))
            for n in range(samples, 0, -1):
                width = min(n, degree)
                take = np.arange(1, width+1, dtype=np.float64)/n
                current = adjoint[1:width+1]
                weights[n-1] = np.sum(current*take*tape[n-1, :width])
                previous = np.zeros_like(adjoint)
                previous[0] = adjoint[0]
                previous[1:width+1] += (1-take)*current
                previous[:width] += take*y[n-1]*current
                adjoint = previous
    except FloatingPointError as error:
        raise ArithmeticError("float64 range error in polynomial cotangents") from error
    if not all(np.isfinite(x).all() for x in (tape, weights, value)):
        raise ArithmeticError("nonfinite polynomial cotangent result")
    return {"sample_count": int(samples), "degree": int(degree),
            "moments": tape[samples].copy(), "value": value, "weights": weights}
