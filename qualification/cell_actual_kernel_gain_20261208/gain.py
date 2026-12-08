"""Conservative real-map bounds for the exact pinned Hepta GRU equation.

Floating trajectories and this real-arithmetic theorem are distinct evidence.
An unsuccessful sufficient condition never establishes instability.
"""

from fractions import Fraction

import numpy as np


def fraction(value):
    return Fraction.from_float(float(value))


def matrix(parameters, name, shape):
    value = np.asarray(parameters[name])
    if value.shape != shape or value.dtype != np.dtype("float64"):
        raise ValueError("expected original binary64 parameter shape")
    if not np.isfinite(value).all():
        raise ValueError("nonfinite parameter cannot have this certificate")
    return [[fraction(value[i, j]) for j in range(shape[1])]
            for i in range(shape[0])]


def gru_gain(model):
    """Return A[j][i] bounding output-j dependence on input-state-i on D.

    The pinned implementation uses row-vector h @ U. The transpose here is
    therefore essential. Input x is identical on both sides of the comparison.
    """
    if model.kind != "gru":
        raise ValueError("this extractor covers the GRU fast state only")
    h, d, p = model.h, model.d, model.params
    uz = matrix(p, "Uz", (h, h))
    ur = matrix(p, "Ur", (h, h))
    un = matrix(p, "Un", (h, h))
    matrix(p, "Wz", (d, h))
    matrix(p, "Wr", (d, h))
    matrix(p, "Wn", (d, h))
    for name in ("bz", "br", "bn"):
        value = np.asarray(p[name])
        if value.shape != (h,) or value.dtype != np.dtype("float64"):
            raise ValueError("expected original binary64 bias shape")
        if not np.isfinite(value).all():
            raise ValueError("nonfinite bias")
    half = all(np.count_nonzero(p[name]) == 0
               for name in ("Uz", "Ur", "Wz", "Wr", "bz", "br"))
    rows = []
    for j in range(h):
        row = []
        for i in range(h):
            identity = Fraction(i == j)
            if half:
                bound = identity / 2 + abs(un[i][j]) / 4
            else:
                # zmin=0, zmax=rmax=1 are global ideal-sigmoid bounds.
                bound = identity + abs(uz[i][j]) / 2 + abs(un[i][j])
                bound += sum(abs(ur[i][k]) * abs(un[k][j]) / 4
                             for k in range(h))
            row.append(bound)
        rows.append(row)
    return {"matrix": rows, "gate_bound": "exact_half" if half else "generic_0_to_1"}


def certificate(gain, weights, kappa):
    rows = gain["matrix"]
    n = len(rows)
    v = [Fraction(x) for x in weights]
    k = Fraction(kappa)
    if n == 0 or len(v) != n or any(len(row) != n for row in rows):
        raise ValueError("square gain and matching weights required")
    if any(x <= 0 for x in v) or not 0 <= k < 1:
        raise ValueError("positive weights and strict contraction bound required")
    if any(x < 0 for row in rows for x in row):
        raise ValueError("gain entries must be nonnegative")
    av = [sum(row[i] * v[i] for i in range(n)) for row in rows]
    passed = all(av[j] <= k * v[j] for j in range(n))
    return {
        "matrix": [[str(x) for x in row] for row in rows],
        "weights": [str(x) for x in v], "kappa": str(k),
        "Av": [str(x) for x in av], "passes": passed,
        "meaning": "sufficient_real_map_certificate" if passed else "inconclusive",
        "gate_bound": gain["gate_bound"],
        "ordinary_max_row_sum": str(max(sum(row) for row in rows)),
    }


def validate_state(state, width):
    value = np.asarray(state["fast"])
    if value.ndim != 2 or value.shape[1] != width:
        raise ValueError("unexpected hidden state shape")
    if not np.isfinite(value).all() or np.max(np.abs(value), initial=0) > 1:
        raise ValueError("state outside the declared [-1,1] domain")
    return value
