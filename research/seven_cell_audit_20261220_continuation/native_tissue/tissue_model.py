"""Fixed circuit fixture and exact rational interconnection allowances."""

import hashlib
import json
from fractions import Fraction

S = 1 << 24


def require(condition, message):
    if not condition:
        raise ValueError(message)


def half_up(numerator, denominator):
    require(
        type(numerator) is int and type(denominator) is int and denominator > 0,
        "integer ratio",
    )
    return (2 * numerator + denominator) // (2 * denominator)


def word(protocol, role, step, node=0, coordinate=0):
    item = dict(
        namespace=protocol["namespace"],
        role=role,
        step=step,
        node=node,
        coordinate=coordinate,
    )
    raw = json.dumps(
        item, sort_keys=True, separators=(",", ":"), ensure_ascii=True
    ).encode("ascii")
    return int.from_bytes(hashlib.sha256(raw).digest()[:8], "little")


def fixture_inputs(protocol):
    require(
        protocol["nodes"] == 7
        and protocol["steps"] == 64
        and protocol["cold_boundary"] == 32,
        "fixed fixture dimensions",
    )
    frames = []
    for step in range(64):
        ticks = 64 + word(protocol, "ticks", step) % 449
        external = [
            [-128 + word(protocol, "external", step, i, j) % 257 for j in range(2)]
            for i in range(7)
        ]
        frames.append(
            dict(
                step=step, ticks=ticks, external_q12=external, hop=1 if step < 32 else 2
            )
        )
    return dict(schema="hepta.native-tissue-inputs.v1", frames=frames)


def initial_states(protocol):
    pattern = protocol["initial_axis_pattern"]
    positive = [[S * v for v in pattern[i % len(pattern)]] for i in range(7)]
    return {"positive": positive, "negative": [[-v for v in row] for row in positive]}


def coupled_parameters(protocol, old, frame):
    """Only old states enter both feedback edges; batch updates never leak here."""
    require(len(old) == 7, "seven old states")
    rows, raw_drives = [], []
    for i in range(7):
        previous = old[(i - frame["hop"]) % 7]
        following = old[(i + frame["hop"]) % 7]
        bx, by = frame["external_q12"][i]
        numerators = [
            65536 * bx + 2 * previous[0] + following[1],
            65536 * by + 2 * previous[1] - following[0],
        ]
        drive = [half_up(value, 65536) for value in numerators]
        require(all(abs(value) <= 4096 for value in drive), "native drive domain")
        rows.append([protocol["damping_q8"][i], protocol["rotation_q8"][i], *drive])
        raw_drives.append(numerators)
    return rows, raw_drives


def radius_squared(states):
    return max(x * x + y * y for x, y in states)


def gap_squared(states):
    return max(
        (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2
        for a, b in zip(states["positive"], states["negative"], strict=True)
    )


def next_allowance(previous, ticks):
    # sqrt(2) <= 3/2 makes every subsequent comparison exact rational arithmetic.
    contraction = Fraction(4096 + 3 * ticks, 4096 + 8 * ticks)
    drive_gain = Fraction(2 * ticks, 512 + ticks)
    allowance = drive_gain * Fraction(3, 8192) + Fraction(3, 2 * S)
    require(contraction <= Fraction(67, 72) and drive_gain <= 1, "uniform bounds")
    return contraction * previous + allowance


def encode_fraction(value):
    return dict(numerator=str(value.numerator), denominator=str(value.denominator))


def decode_fraction(value):
    require(set(value) == {"numerator", "denominator"}, "rational schema")
    denominator = int(value["denominator"])
    require(denominator > 0, "positive denominator")
    return Fraction(int(value["numerator"]), denominator)
