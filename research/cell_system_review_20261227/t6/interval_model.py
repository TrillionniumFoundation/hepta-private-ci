"""Outward binary64 bounds for the saved-world objective and tied derivative.

Inputs denote their exact represented binary64 values. Policy coordinates are
exact Q32 rationals. No experiment data or native operations run on import.
"""
from fractions import Fraction
import math
import sys

S = 1 << 32


def down(x):
    if not math.isfinite(x):
        raise ArithmeticError("Nonfinite interval operation")
    result = math.nextafter(x, -math.inf)
    if not math.isfinite(result):
        raise ArithmeticError("Outward interval endpoint overflow")
    return result


def up(x):
    if not math.isfinite(x):
        raise ArithmeticError("Nonfinite interval operation")
    result = math.nextafter(x, math.inf)
    if not math.isfinite(result):
        raise ArithmeticError("Outward interval endpoint overflow")
    return result


def point(x):
    x = float(x)
    if not math.isfinite(x):
        raise ArithmeticError("Nonfinite interval input")
    return (x, x)


def rational_interval(value):
    value = Fraction(value)
    nearest = float(value)
    represented = Fraction.from_float(nearest)
    return (down(nearest) if represented > value else nearest,
            up(nearest) if represented < value else nearest)


def add(a, b):
    return down(a[0] + b[0]), up(a[1] + b[1])


def subtract(a, b):
    return down(a[0] - b[1]), up(a[1] - b[0])


def multiply(a, b):
    products = (a[0]*b[0], a[0]*b[1], a[1]*b[0], a[1]*b[1])
    if any(not math.isfinite(product) for product in products):
        raise ArithmeticError("Nonfinite interval multiplication product")
    return down(min(products)), up(max(products))


def divide_integer(a, denominator):
    if not isinstance(denominator, int) or not 0 < denominator < (1 << 53):
        raise ValueError("Positive exactly represented denominator required")
    return down(a[0]/denominator), up(a[1]/denominator)


def total(items):
    result = point(0)
    for item in items:
        result = add(result, item)
    return result


def check_environment():
    if (sys.float_info.radix, sys.float_info.mant_dig, sys.float_info.max_exp,
            sys.float_info.rounds) != (2, 53, 1024, 1):
        raise RuntimeError("This interval contract requires nearest IEEE binary64")
    if math.nextafter(0.0, 1.0) != float.fromhex("0x0.0000000000001p-1022"):
        raise RuntimeError("Gradual subnormal interval support required")
    return {"radix": 2, "mantissa_bits": 53, "max_exponent": 1024,
            "rounding_mode_report": 1, "nextafter_subnormals": True,
            "scope": "One outward nextafter for each elementary operation"}


def world_bounds(raw_t, world, horizon):
    if not isinstance(raw_t, int) or not -S < raw_t < S:
        raise ValueError("Interior exact Q32 tied-policy coordinate required")
    # Each numerator has at most 33 bits, so these binary rationals are exact.
    pi = [point((S-raw_t)/(2*S)), point((S+raw_t)/(2*S))]
    reward = [[point(x) for x in row] for row in world["reward"]]
    transitions = [[[point(x) for x in row] for row in state]
                   for state in world["transition"]]
    matrix = [[total(multiply(pi[a], transitions[s][a][n]) for a in range(2))
               for n in range(2)] for s in range(2)]
    matrix_derivative = [[divide_integer(subtract(transitions[s][1][n], transitions[s][0][n]), 2)
                          for n in range(2)] for s in range(2)]
    c = [total(multiply(pi[a], reward[s][a]) for a in range(2)) for s in range(2)]
    dc = [divide_integer(subtract(reward[s][1], reward[s][0]), 2) for s in range(2)]
    beta, gamma = point(world["beta"]), point(world["gamma"])
    values = [point(x) for x in world["terminal"]]
    derivatives = [point(0), point(0)]
    for _ in range(horizon):
        next_values, next_derivatives = [], []
        for state in range(2):
            z = total(multiply(matrix[state][n], values[n]) for n in range(2))
            dz = total(add(multiply(matrix_derivative[state][n], values[n]),
                           multiply(matrix[state][n], derivatives[n])) for n in range(2))
            k = add(beta, multiply(point(2), multiply(gamma, z)))
            next_values.append(add(add(c[state], multiply(beta, z)), multiply(gamma, multiply(z, z))))
            next_derivatives.append(add(dc[state], multiply(k, dz)))
        values, derivatives = next_values, next_derivatives
    initial = [point(x) for x in world["initial"]]
    return (total(multiply(initial[s], values[s]) for s in range(2)),
            total(multiply(initial[s], derivatives[s]) for s in range(2)))


def training_bounds(raw, data, horizon):
    if len(raw) != 2 or raw[0] != raw[1] or not data:
        raise ValueError("Nonempty data and a tied policy required")
    records = [world_bounds(raw[0], world, horizon) for world in data]
    return {"utility": divide_integer(total(row[0] for row in records), len(records)),
            "tied_derivative": divide_integer(total(row[1] for row in records), len(records))}


def acceptance_certificate(current, candidate, raw, proposed, protocol):
    if raw[0] != raw[1] or proposed[0] != proposed[1]:
        raise ValueError("Certificate requires equal tied coordinates")
    delta_t = point((proposed[0]-raw[0])/S)
    directional = multiply(current["tied_derivative"], delta_t)
    improvement = subtract(candidate["utility"], current["utility"])
    rule = protocol["adaptive_acceptance"]
    coefficient = rational_interval(Fraction(rule["armijo_fraction_numerator"], rule["armijo_fraction_denominator"]))
    floor = rational_interval(Fraction(rule["strict_improvement_floor_decimal"]))
    threshold = add(multiply(coefficient, point(max(0.0, directional[1]))), floor)
    passed = directional[0] > 0 and improvement[0] >= threshold[1]
    return {"directional_derivative_interval": directional,
            "training_improvement_interval": improvement,
            "armijo_plus_floor_interval": threshold,
            "certified_acceptance": passed}


def fixed_checks():
    """Known fixed arithmetic cases only; no family generator or native call."""
    environment = check_environment()
    base = {"reward": [[.125, -.25], [.0625, .1875]],
            "transition": [[[.75,.25],[.375,.625]], [[.25,.75],[.875,.125]]],
            "terminal": [.125,-.25], "initial": [.375,.625], "beta": .625}

    def exact(raw_t, world, horizon):
        f = Fraction
        pi = [f(S-raw_t, 2*S), f(S+raw_t, 2*S)]
        r = [[f(x) for x in row] for row in world["reward"]]
        p = [[[f(x) for x in row] for row in state] for state in world["transition"]]
        t = [[sum(pi[a]*p[s][a][n] for a in range(2)) for n in range(2)] for s in range(2)]
        dt = [[(p[s][1][n]-p[s][0][n])/2 for n in range(2)] for s in range(2)]
        c = [sum(pi[a]*r[s][a] for a in range(2)) for s in range(2)]
        dc = [(r[s][1]-r[s][0])/2 for s in range(2)]
        values, deriv = list(map(f, world["terminal"])), [f(0),f(0)]
        beta, gamma = f(world["beta"]), f(world["gamma"])
        for _ in range(horizon):
            z = [sum(t[s][n]*values[n] for n in range(2)) for s in range(2)]
            dz = [sum(dt[s][n]*values[n]+t[s][n]*deriv[n] for n in range(2)) for s in range(2)]
            values = [c[s]+beta*z[s]+gamma*z[s]*z[s] for s in range(2)]
            deriv = [dc[s]+(beta+2*gamma*z[s])*dz[s] for s in range(2)]
        initial = list(map(f, world["initial"]))
        return sum(initial[s]*values[s] for s in range(2)), sum(initial[s]*deriv[s] for s in range(2))

    checks = []
    for gamma in (-.125, 0.0, .125):
        for raw in (0, S//4, -S//2):
            for horizon in (1,2,4):
                world = {**base, "gamma": gamma}
                bounded, expected = world_bounds(raw, world, horizon), exact(raw, world, horizon)
                passed = all(Fraction(interval[0]) <= value <= Fraction(interval[1]) for interval,value in zip(bounded,expected))
                if not passed:
                    raise AssertionError("Outward interval excludes exact rational result")
                checks.append({"gamma":gamma,"raw_t":raw,"horizon":horizon,"contains_exact":True})
    floor = rational_interval(Fraction(1,10**12))
    if not Fraction(floor[0]) <= Fraction(1,10**12) <= Fraction(floor[1]):
        raise AssertionError("Strict decimal improvement floor enclosure failed")
    return {"schema":"hepta.T6.fixed-interval-checks.v1","environment":environment,
            "cases":checks,"all_contain_exact":True,"native_calls":0,
            "new_family_data_generated":False,"training_run":False}
