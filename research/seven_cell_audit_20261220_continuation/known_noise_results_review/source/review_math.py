"""Independent physical-unit Fraction checks; no producer imports."""

import struct
from fractions import Fraction

S = 1 << 24


def require(condition, message):
    if not condition:
        raise ValueError(message)


def count(cost, name, amount=1):
    cost[name] = cost.get(name, 0) + amount


def nearest(value):
    shifted = Fraction(value) + Fraction(1, 2)
    return shifted.numerator // shifted.denominator


def bounded(lam, omega):
    return [max(64, min(512, nearest(lam))), max(-768, min(768, nearest(omega)))]


def solve(matrix, right):
    rows = [
        [Fraction(x) for x in row] + [Fraction(y)]
        for row, y in zip(matrix, right, strict=True)
    ]
    for column in range(2):
        pivot = next((i for i in range(column, 2) if rows[i][column]), None)
        if pivot is None:
            return None
        rows[column], rows[pivot] = rows[pivot], rows[column]
        scale = rows[column][column]
        rows[column] = [x / scale for x in rows[column]]
        for i in range(2):
            if i != column:
                scale = rows[i][column]
                rows[i] = [
                    x - scale * y for x, y in zip(rows[i], rows[column], strict=True)
                ]
    return [row[-1] for row in rows]


def be_step(state, ticks, drive, theta, cost, purpose):
    count(cost, purpose)
    dt, lam, omega = (
        Fraction(ticks, 256),
        Fraction(theta[0], 256),
        Fraction(theta[1], 256),
    )
    matrix = [[1 + dt * lam, dt * omega], [-dt * omega, 1 + dt * lam]]
    right = [
        Fraction(x, S) + dt * Fraction(u, 4096)
        for x, u in zip(state, drive, strict=True)
    ]
    values = solve(matrix, right)
    require(values is not None, "dissipative BE inverse")
    return [nearest(x * S) for x in values]


def ols(rows, cost):
    denominator = nlam = nomega = 0
    for row in rows:
        ticks, (x, y), (hx, hy), (ux, uy) = (row["T"], row["Z"], row["H"], row["U"])
        rx, ry = x - hx - 16 * ticks * ux, y - hy - 16 * ticks * uy
        denominator += (ticks * x) ** 2 + (ticks * y) ** 2
        nlam -= 65536 * ticks * (x * rx + y * ry)
        nomega += 65536 * ticks * (x * ry - y * rx)
        count(cost, "offline_OLS_rows")
    return denominator, nlam, nomega


def iv_physical(rows, cost):
    matrix = [[Fraction(), Fraction()], [Fraction(), Fraction()]]
    right = [Fraction(), Fraction()]
    energy = 0
    for row in rows:
        dt = Fraction(row["T"], 256)
        z = [Fraction(x, S) for x in row["Z"]]
        h = [Fraction(x, S) for x in row["H"]]
        u = [Fraction(x, 4096) for x in row["U"]]
        residual = [z[i] - h[i] - dt * u[i] for i in range(2)]
        instruments = [[dt * u[0], dt * u[1]], [-dt * u[1], dt * u[0]]]
        design = [[-dt * z[0], -dt * z[1]], [-dt * z[1], dt * z[0]]]
        for i in range(2):
            right[i] += sum(
                (a * b for a, b in zip(instruments[i], residual, strict=True)),
                Fraction(),
            )
            for j in range(2):
                matrix[i][j] += sum(
                    (a * b for a, b in zip(instruments[i], design[j], strict=True)),
                    Fraction(),
                )
        energy += row["T"] ** 2 * sum(x * x for x in row["U"])
        count(cost, "offline_IV_rows")
    scale_a, scale_c = 256**2 * 4096 * S, 256**3 * 4096 * S
    scaled = [
        -matrix[0][0] * scale_a,
        -matrix[0][1] * scale_a,
        -right[0] * scale_c,
        right[1] * scale_c,
    ]
    require(all(x.denominator == 1 for x in scaled), "exact moment scale")
    a, b, c, e = (x.numerator for x in scaled)
    return solve(matrix, right), {
        "A": a,
        "B": b,
        "C": c,
        "E": e,
        "determinant": a * a + b * b,
        "instrument_energy": energy,
    }


def score(states, targets, cost):
    require(len(states) == len(targets) == 128, "128 evaluation states")
    errors = []
    for state, target in zip(states, targets, strict=True):
        require(len(state) == len(target) == 2, "two coordinates")
        errors.extend(a - b for a, b in zip(state, target, strict=True))
        count(cost, "offline_metric_rows")
    return sum(x * x for x in errors), max(map(abs, errors))


def metric_matches(record, total, maximum):
    exact = Fraction(total, 256 * S * S)
    require(
        int(record["sse_q48"]) == total
        and record["coordinates"] == 256
        and record["max_abs_error_q24"] == maximum,
        "raw metric",
    )
    saved = record["mse"]
    require(
        Fraction(int(saved["numerator"]), int(saved["denominator"])) == exact
        and saved["value"] == float(exact),
        "exact and float MSE",
    )


def decode_output(raw):
    require(len(raw) == 80, "native output width")
    version, status, lam, omega, rows = struct.unpack_from("<IIHhI", raw)
    require((version, status) == (1, 1), "candidate ABI header")
    values = [int.from_bytes(raw[16:32], "little")]
    for offset in (32, 56):
        sign = struct.unpack_from("<q", raw, offset)[0]
        magnitude = int.from_bytes(raw[offset + 8 : offset + 24], "little")
        require(
            sign in (-1, 0, 1) and (sign == 0) == (magnitude == 0),
            "canonical native wide sign",
        )
        values.append(sign * magnitude)
    return [lam, omega], rows, tuple(values)
