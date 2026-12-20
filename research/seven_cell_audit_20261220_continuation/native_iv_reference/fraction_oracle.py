"""Independent physical-unit IV oracle with generic Fraction elimination."""

import struct
from fractions import Fraction


def nearest(value):
    shifted = Fraction(value) + Fraction(1, 2)
    return shifted.numerator // shifted.denominator


def solve(matrix, right):
    augmented = [list(row) + [value] for row, value in zip(matrix, right, strict=True)]
    for column in range(2):
        pivot = next((i for i in range(column, 2) if augmented[i][column]), None)
        if pivot is None:
            return None
        augmented[column], augmented[pivot] = augmented[pivot], augmented[column]
        scale = augmented[column][column]
        augmented[column] = [x / scale for x in augmented[column]]
        for other in range(2):
            if other != column:
                scale = augmented[other][column]
                augmented[other] = [
                    x - scale * y
                    for x, y in zip(augmented[other], augmented[column], strict=True)
                ]
    return [row[-1] for row in augmented]


def observation_oracle(rows, prior, cost=None):
    """Return (240 candidate bytes or None, diagnostics) for nine-field rows.

    Only U enters drive; only W enters projections. No integer/native reference,
    study generator or optimizer is imported. Validity of W is a separate claim.
    """
    matrix = [[Fraction(), Fraction()], [Fraction(), Fraction()]]
    right = [Fraction(), Fraction()]
    instrument_energy = Fraction()
    for hx, hy, zx, zy, ticks, ux, uy, wx, wy in rows:
        h = [Fraction(hx, 1 << 24), Fraction(hy, 1 << 24)]
        z = [Fraction(zx, 1 << 24), Fraction(zy, 1 << 24)]
        delta = Fraction(ticks, 256)
        drive = [Fraction(ux, 4096), Fraction(uy, 4096)]
        instrument = [Fraction(wx, 4096), Fraction(wy, 4096)]
        residual = [z[i] - h[i] - delta * drive[i] for i in range(2)]
        instruments = [
            [delta * instrument[0], delta * instrument[1]],
            [-delta * instrument[1], delta * instrument[0]],
        ]
        columns = [
            [-delta * z[0], -delta * z[1]],
            [-delta * z[1], delta * z[0]],
        ]
        for i in range(2):
            right[i] += sum(
                (x * y for x, y in zip(instruments[i], residual, strict=True)),
                Fraction(),
            )
            for j in range(2):
                matrix[i][j] += sum(
                    (x * y for x, y in zip(instruments[i], columns[j], strict=True)),
                    Fraction(),
                )
        instrument_energy += sum((x * x for x in instruments[0]), Fraction())
        if cost is not None:
            cost["fraction_oracle_rows"] = cost.get("fraction_oracle_rows", 0) + 1
    scale_a = 256**2 * 4096 * (1 << 24)
    scale_c = 256**3 * 4096 * (1 << 24)
    scaled = [
        -matrix[0][0] * scale_a,
        -matrix[0][1] * scale_a,
        -right[0] * scale_c,
        right[1] * scale_c,
        instrument_energy * 256**2 * 4096**2,
    ]
    if any(value.denominator != 1 for value in scaled):
        raise ArithmeticError("physical quantities did not recover exact grid units")
    a, b, c, e, energy = [value.numerator for value in scaled]
    determinant, nl, no = a * a + b * b, a * c - b * e, b * c + a * e
    solution = solve(matrix, right)
    if (solution is None) != (determinant == 0):
        raise ArithmeticError("generic elimination and exact rank disagree")
    coefficients = (
        tuple(prior)
        if solution is None
        else (
            max(64, min(512, nearest(solution[0] * 256))),
            max(-768, min(768, nearest(solution[1] * 256))),
        )
    )
    values = {
        "A": a,
        "B": b,
        "C": c,
        "E": e,
        "Q": energy,
        "D": determinant,
        "N_lambda": nl,
        "N_omega": no,
    }
    details = {
        "statistics": {key: str(value) for key, value in values.items()},
        "magnitude_bits": {
            key: abs(value).bit_length() for key, value in values.items()
        },
        "coefficients": coefficients,
        "return_status": 0 if solution is None else 240,
        "unprojected_q8": None
        if solution is None
        else [str(x * 256) for x in solution],
    }
    if solution is None:
        return None, details
    encoded = bytearray(struct.pack("<IIHhI", 1, 1, *coefficients, len(rows)))
    for value in (a, b, c, e):
        encoded.extend(struct.pack("<q", (value > 0) - (value < 0)))
        encoded.extend(abs(value).to_bytes(24, "little"))
    encoded.extend(struct.pack("<Q", energy))
    encoded.extend(determinant.to_bytes(24, "little"))
    for value in (nl, no):
        encoded.extend(struct.pack("<q", (value > 0) - (value < 0)))
        encoded.extend(abs(value).to_bytes(24, "little"))
    if len(encoded) != 240:
        raise ArithmeticError("oracle candidate layout size")
    return bytes(encoded), details
