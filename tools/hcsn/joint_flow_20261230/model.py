"""Nine-state stochastic lift of the frozen three-phase HCSN rate rule.

This finite CTMC has H=0 and constant input. It is a new explicit joint
model, not the old probability-state ODE or a continuous first-passage law.
"""

from dataclasses import dataclass
from fractions import Fraction as F

from tools.hcsn.drift_weight_program_20261230.interval import exp, point

SIZE, PARAMETERS = 9, 8
RATE, LIMIT, MAX_BITS = F(5), F(1, 16), 128
BIAS = (F(1, 16), F(-1, 16))
READOUT_HEX = (("0x1.43a58a7a76e8bp-4", "0x1.148932d1c35e4p-1"),
               ("0x1.ba41ad827cc60p-2", "0x1.5f9e52739ebe8p-6"),
               ("0x0.0p+0", "0x1.0000000000000p+0"))


def count(counters, name, amount=1):
    if counters is not None:
        counters[name] = counters.get(name, 0) + amount


def exact(value, name):
    if type(value) is not F:
        raise TypeError(name + " requires Fraction")
    if abs(value.numerator).bit_length() > MAX_BITS or value.denominator.bit_length() > MAX_BITS:
        raise ValueError(name + " exceeds the rational input profile")
    return value


def readout():
    """Recover prior stored binary64 coefficients exactly, without pricing."""
    return tuple(tuple(F(float.fromhex(x)) for x in row) for row in READOUT_HEX)


def state(index):
    return index // 3, index % 3


def parameter(index):
    return index // 4, (index % 4) // 2, index % 2


def weights(value):
    if type(value) is not tuple or len(value) != PARAMETERS:
        raise ValueError("weights require a tuple of eight exact coefficients")
    for x in value:
        if abs(exact(x, "weight")) > LIMIT:
            raise ValueError("weight exceeds the inherited 1/16 box")
    return value


def _zero_matrix():
    return [[point(F()) for _ in range(SIZE)] for _ in range(SIZE)]


@dataclass(frozen=True)
class Generator:
    q: tuple
    dq: tuple
    a: tuple
    b: tuple
    weights: tuple
    external: tuple


def build(value, external=(F(1, 4), F(-1, 4)), *, counters=None):
    count(counters, "generator_attempts")
    value = weights(value)
    if type(external) is not tuple or len(external) != 2:
        raise ValueError("two fixed external coordinates are required")
    for x in external:
        if abs(exact(x, "external")) > 1:
            raise ValueError("external input exceeds [-1,1]")
    c, q = readout(), _zero_matrix()
    dq = [_zero_matrix() for _ in range(PARAMETERS)]
    for s in range(SIZE):
        phases = state(s)
        for i in range(2):
            z = external[i]/4 + BIAS[i]
            z += sum((value[4*i+2*j+channel] * c[phases[j]][channel]
                      for j in range(2) for channel in range(2)), F())
            sigmoid = F(1)/(F(1)+exp(-z, counters=counters))
            ds = sigmoid*(F(1)-sigmoid)
            u, d = F(1)+sigmoid/4, F(5, 4)-sigmoid/4
            phase = phases[i]
            targets = tuple(3*k+phases[1] if i == 0 else 3*phases[0]+k for k in range(3))
            if phase == 0:
                q[s][targets[1]] += u
                q[s][targets[2]] += d
                q[s][s] -= F(9, 4)
            elif phase == 1:
                q[s][targets[0]] += d
                q[s][s] -= d
            else:
                q[s][targets[1]] += F(1)
                q[s][s] -= F(1)
            for j in range(2):
                for channel in range(2):
                    k = 4*i+2*j+channel
                    du = ds*c[phases[j]][channel]/4
                    if phase == 0:
                        dq[k][s][targets[1]] += du
                        dq[k][s][targets[2]] -= du
                    elif phase == 1:
                        dq[k][s][targets[0]] -= du
                        dq[k][s][s] += du
    a = tuple(max(row[parameter(k)[2]] for row in c)/8 for k in range(PARAMETERS))
    b = tuple(max(row[parameter(k)[2]]**2 for row in c)/8 for k in range(PARAMETERS))
    count(counters, "generator_completed")
    return Generator(tuple(tuple(r) for r in q),
                     tuple(tuple(tuple(r) for r in m) for m in dq),
                     a, b, value, external)


def uniformization(generator):
    if not isinstance(generator, Generator):
        raise TypeError("a validated Generator is required")
    matrix = tuple(tuple(x/RATE+(1 if i == j else 0) for j, x in enumerate(row))
                   for i, row in enumerate(generator.q))
    derivatives = tuple(tuple(tuple(x/RATE for x in row) for row in m)
                        for m in generator.dq)
    if any(x.lo < 0 for row in matrix for x in row):
        raise ArithmeticError("uniformization nonnegativity enclosure failed")
    return matrix, derivatives
