"""Independent physical-unit arithmetic for already saved IV-W transcripts."""

import struct
from fractions import Fraction as F

S = 1 << 24


def require(condition, message):
    if not condition:
        raise ValueError(message)


def nearest_box(value, lower, upper):
    shifted = value + F(1, 2)
    return max(lower, min(upper, shifted.numerator // shifted.denominator))


def input_frame(source, output, workspace):
    """Decode saved bytes; return rows or None, and validation rows visited."""
    if len(workspace) != 16 or len(output) != 240:
        return None, None, 0
    count, lam, omega, version = struct.unpack("<QHhI", workspace)
    if not (
        count <= 512
        and len(source) == 26 * count
        and version == 1
        and 64 <= lam <= 512
        and -768 <= omega <= 768
    ):
        return None, None, 0
    rows = []
    for index in range(count):
        row = struct.unpack_from("<iiiiHhhhh", source, 26 * index)
        hx, hy, zx, zy, ticks, ux, uy, wx, wy = row
        if not (
            hx * hx + hy * hy <= (1 << 54)
            and zx * zx + zy * zy <= (1 << 54)
            and ticks <= 512
            and all(abs(value) <= 4096 for value in (ux, uy, wx, wy))
        ):
            return None, None, index + 1
        rows.append(row)
    return rows, (lam, omega), len(rows)


def physical_moments(rows):
    """Physical IV normal equations, solved by Cramer's rule, without producers."""
    matrix = [[F(0), F(0)], [F(0), F(0)]]
    rhs, energy = [F(0), F(0)], F(0)
    for hx, hy, zx, zy, ticks, ux, uy, wx, wy in rows:
        delta = F(ticks, 256)
        z = [F(zx, S), F(zy, S)]
        residual = [
            z[0] - F(hx, S) - delta * F(ux, 4096),
            z[1] - F(hy, S) - delta * F(uy, 4096),
        ]
        instruments = [
            [delta * F(wx, 4096), delta * F(wy, 4096)],
            [-delta * F(wy, 4096), delta * F(wx, 4096)],
        ]
        design = [[-delta * z[0], -delta * z[1]], [-delta * z[1], delta * z[0]]]
        for i in range(2):
            rhs[i] += sum(instruments[i][k] * residual[k] for k in range(2))
            for j in range(2):
                matrix[i][j] += sum(instruments[i][k] * design[j][k] for k in range(2))
        energy += sum(value * value for value in instruments[0])
    moment_scale = 256**2 * 4096 * S
    rhs_scale = 256**3 * 4096 * S
    scaled = [
        -matrix[0][0] * moment_scale,
        -matrix[1][0] * moment_scale,
        -rhs[0] * rhs_scale,
        rhs[1] * rhs_scale,
        energy * 256**2 * 4096**2,
    ]
    require(all(value.denominator == 1 for value in scaled), "integer scale")
    a, b, c, e, q = (value.numerator for value in scaled)
    require(
        matrix[0][1] == matrix[1][0] and matrix[1][1] == -matrix[0][0],
        "IV matrix symmetry",
    )
    values = {
        "A": a,
        "B": b,
        "C": c,
        "E": e,
        "Q": q,
        "D": a * a + b * b,
        "N_lambda": a * c - b * e,
        "N_omega": b * c + a * e,
    }
    determinant = matrix[0][0] * matrix[1][1] - matrix[0][1] * matrix[1][0]
    if determinant == 0:
        require(values["D"] == 0, "singularity equivalence")
        return values, None
    solution = [
        256 * (rhs[0] * matrix[1][1] - matrix[0][1] * rhs[1]) / determinant,
        256 * (matrix[0][0] * rhs[1] - rhs[0] * matrix[1][0]) / determinant,
    ]
    require(
        solution
        == [F(values["N_lambda"], values["D"]), F(values["N_omega"], values["D"])],
        "Q8 scale",
    )
    return values, solution


def output_bytes(values, solution, count):
    coeff = [nearest_box(solution[0], 64, 512), nearest_box(solution[1], -768, 768)]
    raw = bytearray(240)
    struct.pack_into("<IIHhI", raw, 0, 1, 1, *coeff, count)
    for name, offset in (
        ("A", 16),
        ("B", 48),
        ("C", 80),
        ("E", 112),
        ("N_lambda", 176),
        ("N_omega", 208),
    ):
        value = values[name]
        struct.pack_into("<q", raw, offset, (value > 0) - (value < 0))
        raw[offset + 8 : offset + 32] = abs(value).to_bytes(24, "little")
    struct.pack_into("<Q", raw, 144, values["Q"])
    raw[152:176] = values["D"].to_bytes(24, "little")
    return bytes(raw), coeff


def search_schedule(numerator, denominator, lower, upper):
    """Audit the old reference comparison count, without calling its estimator."""
    count = 0
    while lower <= upper:
        midpoint = (lower + upper) // 2
        count += 1
        if 2 * numerator >= (2 * midpoint - 1) * denominator:
            lower = midpoint + 1
        else:
            upper = midpoint - 1
    return count
