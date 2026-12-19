"""Distinct-index estimates of a polynomial of a population mean and its gradient.

Pairs (Y_i, G_i) must be IID across i, with E[G_i] = gradient E[Y_i].
Within-pair dependence is permitted. Coefficients are fixed. The estimand is
psi(E[Y]), not E[psi(Y)]. This CPU/F64 kernel does not verify sampling assumptions.
"""
import numpy as np


def _real_finite(value, name):
    array = np.asarray(value)
    if array.dtype.kind not in "iuf":
        raise TypeError(name + " must contain real numeric values")
    with np.errstate(over="raise", invalid="raise", under="raise"):
        try:
            array = array.astype(np.float64, copy=False)
        except FloatingPointError as error:
            raise ValueError(name + " cannot be represented in float64") from error
    if not np.isfinite(array).all():
        raise ValueError(name + " must be finite")
    return array


def polynomial_mean_estimate(values, sample_gradients, coefficients):
    """Return moments [d+1], moment_gradients [d+1,P], value and gradient [P].

    values has shape [M]; gradients has shape [M,P] (or [M] for P=1).
    coefficients[k] multiplies (E[Y])**k, including any trailing zeros.
    Require M>=max(1,d). Time O(M*d*P), working memory O(d*P).
    Unbiasedness is an exact-arithmetic statement under the documented IID and
    moment assumptions; float64 roundoff remains. Detected numerical range
    errors raise ArithmeticError instead of clipping or dropping sample pairs.
    """
    y = _real_finite(values, "values")
    g = _real_finite(sample_gradients, "sample_gradients")
    c = _real_finite(coefficients, "coefficients")
    if y.ndim != 1 or y.size == 0:
        raise ValueError("values must be a nonempty one-dimensional array")
    if g.ndim == 1:
        g = g[:, None]
    if g.ndim != 2 or g.shape[0] != y.size or g.shape[1] == 0:
        raise ValueError("sample_gradients must have shape [M,P], P>=1")
    if c.ndim != 1 or c.size == 0:
        raise ValueError("coefficients must be a nonempty one-dimensional array")
    degree, parameters = c.size - 1, g.shape[1]
    if y.size < degree:
        raise ValueError("M must be at least the declared polynomial degree")
    moments = np.zeros(degree + 1, dtype=np.float64)
    derivatives = np.zeros((degree + 1, parameters), dtype=np.float64)
    moments[0] = 1.0
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise", under="raise"):
            for n, (value, grad) in enumerate(zip(y, g), start=1):
                # Descending order preserves the previous n-1 state at k-1.
                # U=E/C(n,k), H=D/C(n,k): no large binomial intermediate.
                for k in range(min(n, degree), 0, -1):
                    take, keep = k / n, (n - k) / n
                    derivatives[k] = keep * derivatives[k] + take * (
                        grad * moments[k - 1] + value * derivatives[k - 1])
                    moments[k] = keep * moments[k] + take * value * moments[k - 1]
            value = float(np.sum(c * moments))
            gradient = np.sum(c[:, None] * derivatives, axis=0)
    except FloatingPointError as error:
        raise ArithmeticError("float64 range error in polynomial estimator") from error
    if not all(np.isfinite(x).all() for x in (moments, derivatives, value, gradient)):
        raise ArithmeticError("nonfinite polynomial estimate")
    return {"sample_count": int(y.size), "parameter_count": int(parameters),
            "degree": int(degree), "moments": moments, "moment_gradients": derivatives,
            "value": value, "gradient": gradient}
