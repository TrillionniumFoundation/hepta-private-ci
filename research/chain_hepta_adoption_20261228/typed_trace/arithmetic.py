"""Independent format and policy arithmetic, no Rust execution or model data."""
from fractions import Fraction
import json
import struct

LIMIT = 8192
Q = 1 << 24
H = 8 * Q
U64 = struct.Struct(">Q")
I32 = struct.Struct(">i")
I64 = struct.Struct(">q")
# Synthetic markers stand in for opaque identity fields. No digest algorithm.
MARKERS = [bytes([x]) * 32 for x in range(1, 10)]


def require(test):
    if not test:
        raise ArithmeticError("accounting invariant")


def compare(width, rule, values, scaled):
    prefix = bytes([rule]) + b"".join(MARKERS[:7]) + struct.pack(">QQQ", 2, 20, width)
    tail = b"".join(x.to_bytes(16, "big", signed=True) for x in scaled) + MARKERS[7]
    wide = b"HTR2" + prefix + b"".join(I64.pack(v) for v in values) + tail
    small = b"HTP2" + MARKERS[8] + prefix + b"".join(I32.pack(v) for v in values) + tail
    channels = small[285:285 + 8 * width]
    inflated = b"HTR2" + small[36:285] + b"".join(
        I64.pack(x) for (x,) in struct.iter_unpack(">i", channels)
    ) + small[285 + 8 * width:]
    require(wide == inflated)
    require(U64.unpack(wide[245:253])[0] == width)
    require(wide[69:101] == MARKERS[2] and wide[133:165] == MARKERS[4])
    require(len(wide) == 285 + 32 * width)
    require(len(small) == 317 + 24 * width)
    return len(wide), len(small)


def sizes():
    endpoints = [-H, -H + 1, -1, 0, 1, H - 1, H]
    rows = {}
    for rule in (37, 48):
        for width in range(1, 257):
            frame = [endpoints[i % 7] for i in range(2 * width)]
            scaled = [
                (x << rule) + (1 if x <= 0 else -1) for x in frame[:width]
            ]
            rows[width] = compare(width, rule, frame, scaled)
    return rows


def fixtures(rows):
    out = []
    for width in (247, 248, 256):
        predictions = []
        for rule in (37, 48):
            f = 2 ** rule
            rounded = int if rule == 37 else round
            drive = [Q] * 31 + [H, -H] + [0] * (width - 33)
            state = [x * f for x in drive]
            for turn in (1, 2):
                if turn == 2:
                    drive[0] += 1
                    state = [rounded(Fraction(x + y * f, 2)) for x, y in zip(state, drive)]
                    require(state[0] == Q * f + f // 2)
                require(compare(width, rule, drive * 2, state) == rows[width])
                activation = [rounded(Fraction(x, f)) for x in state]
                active = sum(x > 0 for x in activation) * 1_000_000 // width
                error = sum(abs(x - y) for x, y in zip(activation, drive)) // width
                require(100_000 <= active <= 300_000 and error == 0)
                # All other test decision gates are in range. Ties select index 0.
                require(activation[0] == activation[1] == activation[4] == Q)
                predictions.append(tuple("a" if n <= LIMIT else "abstain" for n in rows[width]))
        require(len(set(predictions)) == 1)
        out.append(dict(width=width, active_ppm=active, htr2_bytes=rows[width][0],
                        htp2_bytes=rows[width][1], htr2_choice=predictions[0][0],
                        htp2_choice=predictions[0][1]))
    return out



def formula_checks():
    maximum = 86_400_000_000
    values = {}
    for k in (37, 48):
        f = 2 ** k
        oracle = int if k == 37 else round
        count = 0
        for tau in (1, 10, maximum):
            for dt in (1, 2, 10, maximum, 2**64 - 2):
                for x in (0, 1, 2, -1, -2, -H * f, H * f):
                    for drive in (0, -1, 1, -H, H):
                        d = drive * f
                        n, s = tau * (x - d), tau + dt
                        q = (1 if n >= 0 else -1) * (abs(n) // s)
                        r, b = n - q * s, d + q
                        if k == 37:
                            y = b - int(b > 0 and r < 0) + int(b < 0 and r > 0)
                        else:
                            extra = 2 * abs(r) > s or (2 * abs(r) == s and b % 2 != 0)
                            y = b + ((r > 0) - (r < 0)) * int(extra)
                        target = Fraction(tau * x + dt * d, s)
                        require(y == oracle(target))
                        require(min(x, d) <= y <= max(x, d))
                        require(abs(n) < 2 ** (102 if k == 37 else 113))
                        count += 1
        delta = Fraction(1, 1 if k == 37 else 2)
        internal = delta * (maximum + 1) / f
        values[str(k)] = {
            "scalar_equations": count,
            "uniform_internal_error_q24_less_than": str(internal),
            "uniform_projected_error_q24_less_than": str(internal + delta),
            "first_scaled_update_from_zero_at_Q_tau_max_dt_1": oracle(Fraction(Q * f, maximum + 1)),
        }
    return values


def design_accounting():
    # Future research only, no owner or implementation claim.
    maximum = 86_400_000_000
    for tau in (1, 10, 2**36, maximum):
        for tag in (0, 1):
            field = ((tau - 1) * 2 + tag).to_bytes(5, "big")
            require(field[0] < 64)
            n = int.from_bytes(field, "big")
            require(n // 2 + 1 == tau and n % 2 == tag)
    one = 317 + 256 * (24 + 5)
    two = 317 + 2 * (8 + 1) + 256 * (8 + 10 * 2)
    three = 317 + 3 * (8 + 1) + 256 * (8 + 10 * 3)
    require(one <= 8192 and two <= 8192 < three)
    for h in (-H, -1, 0, 1, H):
        for k in (37, 48):
            x = h * (2 ** k)
            require(int.from_bytes(x.to_bytes(10, "big", signed=True), "big", signed=True) == x)
    return dict(width=256, per_coordinate_5byte_clock_bytes=one,
                two_global_modes_bytes=two, three_global_modes_bytes=three)


def main():
    rows = sizes()
    counts = {name: sum(v[i] <= LIMIT for v in rows.values())
              for i, name in enumerate(("HTR2", "HTP2"))}
    require(counts == {"HTR2": 247, "HTP2": 256})
    require(rows[256] == (8477, 6461))
    print(json.dumps(dict(
        scope="independent synthetic arithmetic only",
        rounding=formula_checks(),
        proposed_formats_only=design_accounting(),
        checkpoint_budget_bytes=LIMIT,
        synthetic_roundtrips=2 * len(rows),
        positive_widths_within_budget=counts,
        fixture_pair_steps=3 * 2 * 2,
        predicted_owner_outcomes=fixtures(rows),
        width_256_saved_bytes=rows[256][0] - rows[256][1],
        width_256_free_bytes=LIMIT - rows[256][1],
        first_strict_savings_width=min(w for w, (a, b) in rows.items() if b < a),
    ), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
