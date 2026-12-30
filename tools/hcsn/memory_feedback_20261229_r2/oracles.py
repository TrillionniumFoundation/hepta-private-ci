"""Independent component-dynamics assembly and actual coupled PDMP drift."""

from fractions import Fraction as F
import itertools

import numpy as np


def sparse_entries(result):
    n, kmax = len(result["D"]), len(result["rates"])
    entries = []
    for i in range(n):
        entries.append((i, i, -result["D"][i]))
        for j in range(n):
            for k in range(kmax):
                entries.append((i, n+j*kmax+k,
                                result["influence"][i][j]*result["weights"][k]))
        for k, rate in enumerate(result["rates"]):
            row = n+i*kmax+k
            drive = rate if result["mode"] == "lowpass" else F(1)
            entries.extend(((row, i, drive), (row, row, -rate)))
    return n*(kmax+1), entries


def weighted_columns(result):
    _, entries = sparse_entries(result)
    metric = result["alpha"]+tuple(x for row in result["beta"] for x in row)
    left = [result["gamma"]*x for x in metric]
    for row, col, value in entries:
        left[col] += metric[row]*value
    return left


def dense_matrix(result):
    size, entries = sparse_entries(result)
    matrix = np.zeros((size, size))
    for row, col, value in entries:
        matrix[row, col] += float(value)
    return matrix


def states(patterns, rates, mode):
    output = []
    n, kmax = 2, len(rates)
    for r in itertools.product((F(0), F(1)), repeat=n):
        for pattern in patterns:
            q = tuple(F(v)/(rates[index % kmax] if mode == "raw" else 1)
                      for index, v in enumerate(pattern))
            output.append((r, q))
    return output


def actual_drift(first, second, result, recovery, lower, epsilon):
    """Exact joint marked-jump generator and right derivative of abs(q-q')."""
    r, q = first
    s, p = second
    n, kmax = len(r), len(result["rates"])
    w, matrix = result["weights"], result["influence"]
    y = [sum(w[k]*q[i*kmax+k] for k in range(kmax)) for i in range(n)]
    x = [sum(w[k]*p[i*kmax+k] for k in range(kmax)) for i in range(n)]
    z = [abs(r[i]-s[i]) for i in range(n)]
    d = [abs(a-b) for a, b in zip(q, p)]
    ready_drift = []
    for i in range(n):
        a = r[i]*(lower[i]+sum(matrix[i][j]*y[j] for j in range(n)))
        b = s[i]*(lower[i]+epsilon[i]+sum(matrix[i][j]*x[j] for j in range(n)))
        common = min(a, b)
        jump = (-common*z[i] + (a-common)*(abs(s[i])-z[i])
                + (b-common)*(abs(r[i])-z[i]))
        ready_drift.append(jump-recovery[i]*z[i])
    memory_drift, memory_upper = [], []
    for i in range(n):
        for k, rate in enumerate(result["rates"]):
            index = i*kmax+k
            drive = rate if result["mode"] == "lowpass" else F(1)
            difference = q[index]-p[index]
            velocity = drive*(r[i]-s[i])-rate*difference
            derivative = (1 if difference > 0 else -1)*velocity if difference else abs(velocity)
            memory_drift.append(derivative)
            memory_upper.append(drive*z[i]-rate*d[index])
    ready_upper = [
        -result["D"][i]*z[i]+epsilon[i]
        +sum(matrix[i][j]*sum(w[k]*d[j*kmax+k] for k in range(kmax))
             for j in range(n)) for i in range(n)
    ]
    metric = result["alpha"]+tuple(v for row in result["beta"] for v in row)
    actual = ready_drift+memory_drift
    upper = ready_upper+memory_upper
    distance = sum(a*b for a, b in zip(metric, z+d))
    change = sum(a*b for a, b in zip(metric, actual))
    forcing = sum(a*b for a, b in zip(result["alpha"], epsilon))
    return dict(component=all(a <= b for a, b in zip(actual, upper)),
                contraction=change <= -result["gamma"]*distance+forcing,
                actual=actual, upper=upper, distance=distance,
                drift=change, bound=-result["gamma"]*distance+forcing)
