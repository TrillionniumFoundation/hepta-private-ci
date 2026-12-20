"""Exact host statistics and grid maps; no native-qualification claim for IV."""

from .study_io import bump, require


def rounded_ratio(numerator, denominator):
    require(
        type(numerator) is int and type(denominator) is int and denominator > 0,
        "integer ratio with positive denominator",
    )
    return (2 * numerator + denominator) // (2 * denominator)


def grid(numerators, denominator, prior, cost):
    unbounded = [rounded_ratio(n, denominator) for n in numerators]
    bump(cost, "host_ratio_evaluations", 2)
    bounded = [max(64, min(512, unbounded[0])), max(-768, min(768, unbounded[1]))]
    return {
        "coefficients_q8": bounded,
        "unclipped_q8": [str(value) for value in unbounded],
        "clipped_coordinates": [
            a != b for a, b in zip(unbounded, bounded, strict=True)
        ],
        "numerators": [str(x) for x in numerators],
        "denominator": str(denominator),
        "disposition": "unchanged" if bounded == prior else "candidate",
    }


def hold(prior, reason):
    return {
        "coefficients_q8": list(prior),
        "disposition": "HOLD",
        "hold_reason": reason,
        "clipped_coordinates": [False, False],
    }


def corrected(native, rows, amplitude, prior, cost):
    """Only observed rows, a native result and preset variance enter this API."""
    require(type(amplitude) is int and amplitude >= 0, "preset Q24 amplitude")
    sum_t = sum_t2 = 0
    for row in rows:
        ticks = row["T"]
        sum_t += ticks
        sum_t2 += ticks * ticks
        bump(cost, "known_noise_time_rows")
    terms = {"amplitude_q24": amplitude, "sum_T": str(sum_t), "sum_T2": str(sum_t2)}
    if native is None:
        return dict(
            hold(prior, "ordinary native D=0; output was not decoded"), correction=terms
        )
    denominator = int(native["D"]) - 2 * amplitude * amplitude * sum_t2
    nlam = int(native["N_lambda"]) + 131072 * amplitude * amplitude * sum_t
    nomega = int(native["N_omega"])
    terms.update(
        D_corrected=str(denominator),
        N_lambda_corrected=str(nlam),
        N_omega_corrected=str(nomega),
    )
    bump(cost, "known_noise_statistics_corrections")
    if denominator <= 0:
        return dict(
            hold(prior, "corrected denominator is nonpositive"), correction=terms
        )
    return dict(grid([nlam, nomega], denominator, prior, cost), correction=terms)


def instrument(rows, prior, cost):
    """U moments use no amplitude, clean observations or teacher parameters."""
    a = b = c = e = energy = 0
    for row in rows:
        hx, hy = row["H"]
        zx, zy = row["Z"]
        ux, uy = row["U"]
        ticks = row["T"]
        rx, ry = zx - hx - 16 * ticks * ux, zy - hy - 16 * ticks * uy
        a += ticks * ticks * (ux * zx + uy * zy)
        b += ticks * ticks * (-uy * zx + ux * zy)
        c -= 65536 * ticks * (ux * rx + uy * ry)
        e += 65536 * ticks * (-uy * rx + ux * ry)
        energy += ticks * ticks * (ux * ux + uy * uy)
        bump(cost, "instrument_observation_rows")
    denominator = a * a + b * b
    nl, no = a * c - b * e, b * c + a * e
    moments = {
        "A": str(a),
        "B": str(b),
        "C": str(c),
        "E": str(e),
        "determinant": str(denominator),
        "instrument_energy": str(energy),
        "normalized_squared_gain_units": "(Q24 integer state / Q12 integer drive)^2; not dimensionless",
        "normalized_squared_gain": None
        if energy == 0
        else {"numerator": str(denominator), "denominator": str(energy * energy)},
        "bit_lengths": {
            key: abs(value).bit_length()
            for key, value in (
                ("A", a),
                ("B", b),
                ("C", c),
                ("E", e),
                ("determinant", denominator),
                ("N_lambda", nl),
                ("N_omega", no),
            )
        },
    }
    bump(cost, "instrument_moment_solves")
    if denominator == 0:
        return dict(hold(prior, "instrument determinant is zero"), moments=moments)
    return dict(grid([nl, no], denominator, prior, cost), moments=moments)
