"""Independent exact finite-law references; imports no candidate module."""
from fractions import Fraction as F
from math import isqrt


def rational(raw):
    if type(raw) is not dict or set(raw) != {"numerator", "denominator"}:
        raise ValueError("canonical rational pair required")
    a, b = raw["numerator"], raw["denominator"]
    if type(a) is not str or type(b) is not str or max(len(a), len(b)) > 160:
        raise ValueError("bounded integer text required")
    n, d = int(a), int(b)
    if str(n) != a or str(d) != b or d <= 0:
        raise ValueError("canonical integer text required")
    value = F(n, d)
    if value.numerator != n or value.denominator != d:
        raise ValueError("reduced rational required")
    if max(abs(n).bit_length(), d.bit_length()) > 512:
        raise ValueError("reference input bit bound")
    return value


def bounded(value, row, name):
    row[name] = value
    if type(value) is not F:
        raise TypeError("reference exact Fraction")
    if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > 1024:
        raise ValueError("reference intermediate bit bound")
    return value


def moments(atoms, row):
    row.update({"atoms": atoms, "partial": [], "centered_partial": []})
    mass = mean = second = F(0)
    for i, (p, y) in enumerate(atoms):
        row["current_atom"] = i
        mass = bounded(mass + p, row, "mass")
        mean = bounded(mean + p * y, row, "mean")
        second = bounded(second + p * y * y, row, "second")
        row["partial"].append((mass, mean, second))
    if mass != 1:
        raise ValueError("reference mass")
    centered = F(0)
    for i, (p, y) in enumerate(atoms):
        row["current_centered_atom"] = i
        centered = bounded(centered + p * (y - mean) ** 2, row, "centered")
        row["centered_partial"].append(centered)
    variance = bounded(second - mean * mean, row, "variance")
    if variance != centered or variance < 0:
        raise ValueError("reference central moment")
    row["current_atom"] = row["current_centered_atom"] = None
    row["status"] = "RETURNED"
    return mean, second, variance


def surrogate(mu, second, beta, delta, eta, scale, row):
    row.update({"mean": mu, "second": second, "beta": beta, "delta": delta,
                "eta": eta, "lambda": scale})
    quadratic = bounded(second - 2 * eta * mu + eta * eta, row, "quadratic")
    expected_utility = bounded(mu - beta * quadratic / (2 * scale),
                               row, "expected_utility")
    constant = bounded(beta * delta * (1 - (scale + 1 / scale) / 2),
                       row, "constant")
    value = bounded(expected_utility + constant, row, "G")
    row["status"] = "RETURNED"
    return value


def grid_reference(moment_rows, beta, delta, eta, scale, row):
    row.update({"eta": eta, "lambda": scale, "policies": []})
    best_name = None
    best_value = None
    for name, data in moment_rows:
        item = {"name": name, "status": "ENTERED"}
        row["policies"].append(item)
        value = surrogate(data["mean"], data["second"], beta, delta, eta, scale, item)
        if best_value is None or value > best_value:
            best_name, best_value = name, value
    row.update({"selected_policy": best_name, "G": best_value, "status": "RETURNED"})
    return best_name, best_value


def independent_root(value, row, counter):
    row.update({"radicand": value, "precision": 64, "status": "ENTERED"})
    if value < 0:
        raise ValueError("reference negative root")
    scale = 1 << 64
    numerator = value.numerator * scale * scale
    denominator = value.denominator
    row.update({"scaled_numerator": numerator, "denominator": denominator,
                "integer_quotient": numerator // denominator})
    counter["entered"] += 1
    k = isqrt(row["integer_quotient"])
    row["returned_isqrt"] = k
    counter["returned"] += 1
    row["lower_square_times_denominator"] = k * k * denominator
    row["next_square_times_denominator"] = (k + 1) * (k + 1) * denominator
    if not row["lower_square_times_denominator"] <= numerator < row["next_square_times_denominator"]:
        raise ValueError("reference root witness")
    lower = F(k, scale)
    upper = lower if k * k * denominator == numerator else F(k + 1, scale)
    row.update({"lower": lower, "upper": upper, "status": "RETURNED"})
    return lower, upper


def objective_from_band(mean, beta, delta, root_band, row):
    lo, hi = root_band
    row.update({"mean": mean, "beta": beta, "delta": delta, "root_band": root_band})
    lower = bounded(mean + beta * delta - beta * delta * hi, row, "lower")
    upper = bounded(mean + beta * delta - beta * delta * lo, row, "upper")
    return lower, upper
