"""Independent floating and high-precision references, never certificates.

This module does not import the interval generator, propagation or moments.
Its numerical agreements are diagnostics; the interval arithmetic supplies
the deterministic enclosure contract.
"""

from fractions import Fraction

READOUT = (("0x1.43a58a7a76e8bp-4", "0x1.148932d1c35e4p-1"),
           ("0x1.ba41ad827cc60p-2", "0x1.5f9e52739ebe8p-6"),
           ("0x0.0p+0", "0x1.0000000000000p+0"))


def increment(counters, key, amount=1):
    if counters is not None:
        counters[key] = counters.get(key, 0)+amount


def matrices(weights, external, number, exponential):
    """Assemble by explicit directed edges using independent arithmetic."""
    zero, one = number(0), number(1)
    q = [[zero for _ in range(9)] for _ in range(9)]
    directions = [[[zero for _ in range(9)] for _ in range(9)] for _ in range(8)]
    c = [[number(Fraction(float.fromhex(x))) for x in row] for row in READOUT]
    w = [number(x) for x in weights]
    bias = (one/16, -one/16)
    for source in range(9):
        a, b = divmod(source, 3)
        for neuron, phase in enumerate((a, b)):
            z = number(external[neuron])/4+bias[neuron]
            features = (c[a][0], c[a][1], c[b][0], c[b][1])
            z += sum((w[4*neuron+j]*features[j] for j in range(4)), zero)
            sig = one/(one+exponential(-z))
            derivative = sig*(one-sig)/4
            edges = ((1, one+sig/4, 1), (2, 5*one/4-sig/4, -1)) if phase == 0 else (
                ((0, 5*one/4-sig/4, -1),) if phase == 1 else ((1, one, 0),))
            for destination_phase, rate, sign in edges:
                destination = 3*destination_phase+b if neuron == 0 else 3*a+destination_phase
                q[source][destination] += rate
                q[source][source] -= rate
                for coordinate, feature in enumerate(features):
                    change = sign*derivative*feature
                    direction = directions[4*neuron+coordinate]
                    direction[source][destination] += change
                    direction[source][source] -= change
    return q, directions


def moment_values(probability, responses, payoff, number, square_root):
    zero, one = number(0), number(1)
    y = [number(x) for x in payoff]
    if min(payoff) == max(payoff):
        derivative = {name: zero for name in ("mean", "second", "variance", "F")}
        return {"mean": y[0], "second": y[0]*y[0], "variance": zero, "F": y[0],
                "derivatives": {coordinate: dict(derivative) for coordinate in responses}}
    m = sum((p*x for p, x in zip(probability, y)), zero)
    q = sum((p*x*x for p, x in zip(probability, y)), zero)
    v = q-m*m
    root = square_root(one+v)
    result = {"mean": m, "second": q, "variance": v, "F": m-(root-one)/10,
              "derivatives": {}}
    for coordinate, response in responses.items():
        dm = sum((p*x for p, x in zip(response, y)), zero)
        dq = sum((p*x*x for p, x in zip(response, y)), zero)
        dv = dq-2*m*dm
        result["derivatives"][coordinate] = {
            "mean": dm, "second": dq, "variance": dv, "F": dm-dv/(20*root)}
    return result


def scipy_reference(case, payoffs, *, coordinates=tuple(range(8)), counters=None):
    import math
    import numpy as np
    from scipy.linalg import expm, expm_frechet

    increment(counters, "scipy_reference_attempts")
    q, dq = matrices(case["weights"], case.get("external", (Fraction(1, 4), Fraction(-1, 4))), float, math.exp)
    q, dq = np.asarray(q), np.asarray(dq)
    t = float(case["time"])
    p0 = np.asarray([float(x) for x in case["initial"]])
    increment(counters, "scipy_expm_attempts")
    p = p0@expm(t*q)
    increment(counters, "scipy_expm_completed")
    dp = {}
    for k in coordinates:
        direction = dq[k]
        increment(counters, "scipy_frechet_attempts")
        dp[k] = p0@expm_frechet(t*q, t*direction, compute_expm=False)
        increment(counters, "scipy_frechet_completed")
    values = {name: moment_values(p, dp, y, float, math.sqrt) for name, y in payoffs.items()}
    increment(counters, "scipy_reference_completed")
    return {"p": p.tolist(), "dp": {k: value.tolist() for k, value in dp.items()},
            "moments": values, "method": "scipy_dense_expm_and_declared_Frechet_directions",
            "coordinates": coordinates}


def mpmath_reference(case, payoffs, *, coordinates=(2, 5), counters=None):
    import mpmath as mp

    increment(counters, "mpmath_reference_attempts")
    with mp.workdps(100):
        def number(value):
            value = Fraction(value)
            return mp.mpf(value.numerator)/value.denominator
        q, dq = matrices(case["weights"], case.get("external", (Fraction(1, 4), Fraction(-1, 4))), number, mp.exp)
        q = mp.matrix(q)
        t = number(case["time"])
        p0 = mp.matrix([[number(x) for x in case["initial"]]])
        increment(counters, "mpmath_expm9_attempts")
        p_matrix = p0*mp.expm(t*q)
        increment(counters, "mpmath_expm9_completed")
        p = [p_matrix[0, j] for j in range(9)]
        responses = {}
        for coordinate in coordinates:
            block = mp.zeros(18)
            for i in range(9):
                for j in range(9):
                    block[i, j] = block[i+9, j+9] = t*q[i, j]
                    block[i, j+9] = t*dq[coordinate][i][j]
            increment(counters, "mpmath_expm18_attempts")
            result = mp.expm(block)
            increment(counters, "mpmath_expm18_completed")
            responses[coordinate] = [sum(p0[0, i]*result[i, j+9] for i in range(9)) for j in range(9)]
        values = {name: moment_values(p, responses, y, number, mp.sqrt) for name, y in payoffs.items()}
        def decimal(value):
            if isinstance(value, dict):
                return {key: decimal(item) for key, item in value.items()}
            if isinstance(value, (list, tuple)):
                return [decimal(item) for item in value]
            return mp.nstr(value, 100)
        increment(counters, "mpmath_reference_completed")
        return {"p": decimal(p), "dp": decimal(responses), "moments": decimal(values),
                "method": "mpmath_100dps_expm9_and_selected_expm18_blocks",
                "precision_digits": 100, "rigorous_reference_error_bound": None}
